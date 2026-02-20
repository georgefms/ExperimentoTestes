# tests/conftest.py
import json
import os
import subprocess
import sys
import pytest
import testinfra

# ----------------------------------------------------------------------
# Helpers internos
# ----------------------------------------------------------------------
def _run_ansible_inventory(inv_path: str) -> dict:
    """
    Executa ``ansible-inventory -i <inv_path> --list`` e devolve o
    dicionário JSON.  Levanta RuntimeError se o comando falhar ou não
    gerar JSON válido.
    """
    # ``-i`` aceita tanto arquivos INI quanto YAML.  Não usamos
    # ``--output`` porque ele não existe (versões <2.9 dão erro).
    cmd = ["ansible-inventory", "-i", inv_path, "--list"]
    try:
        completed = subprocess.run(
            cmd,
            check=True,
            capture_output=True,
            text=True,
        )
    except FileNotFoundError:
        # Se o binário ansible‑inventory não estiver no PATH,
        # abortamos imediatamente – sem isso o resto dos testes é inútil.
        raise RuntimeError(
            "O comando 'ansible-inventory' não foi encontrado. "
            "Instale o pacote 'ansible' (ex.: pip install ansible) "
            "ou adicione o diretório contendo o binário ao PATH."
        )
    except subprocess.CalledProcessError as exc:
        raise RuntimeError(
            f"Erro ao executar {' '.join(cmd)}:\n"
            f"stdout:\n{exc.stdout}\nstderr:\n{exc.stderr}"
        ) from exc

    # O ansible costuma imprimir mensagens de debug para *stderr*.
    # Ainda assim, o JSON vem em stdout, então basta carregar.
    try:
        return json.loads(completed.stdout)
    except json.JSONDecodeError as jde:
        raise RuntimeError(
            f"O output de {' '.join(cmd)} não é JSON válido.\n"
            f"stdout (primeiros 200 bytes):\n{completed.stdout[:200]}\n"
            f"stderr:\n{completed.stderr}"
        ) from jde


# ----------------------------------------------------------------------
# Fixtures públicas (visíveis nos testes)
# ----------------------------------------------------------------------
@pytest.fixture(scope="session")
def inventory():
    """
    Carrega o inventário Ansible (formato INI ou YAML) usando ansible‑inventory.
    O caminho pode ser sobrescrito pela variável de ambiente
    ``ANSIBLE_INVENTORY`` ou pelo parâmetro ``--ansible-inventory`` do pytest.
    """
    inv_path = os.getenv(
        "ANSIBLE_INVENTORY",
        # o parâmetro ``--ansible-inventory`` do pytest coloca a mesma
        # variável de ambiente antes de chamar os fixtures.
        "inventario.txt",
    )
    if not os.path.exists(inv_path):
        raise RuntimeError(f"Inventário não encontrado em {inv_path!r}")

    return _run_ansible_inventory(inv_path)


@pytest.fixture(scope="session")
def hostvars(inventory):
    """
    Dicionário ``hostvars`` (``_meta.hostvars``) contendo todas as
    variáveis estáticas definidas no inventário.
    """
    return inventory.get("_meta", {}).get("hostvars", {})


@pytest.fixture(scope="session")
def client_hosts(inventory):
    """
    Lista de hosts que pertencem ao grupo ``maquinas_remotas``.
    Se o grupo não existir, retorna lista vazia (os testes que dependem
    dele serão marcados como skip).
    """
    return inventory.get("maquinas_remotas", [])


# ----------------------------------------------------------------------
# Host conversion – disponibiliza o fixture padrão do testinfra
# ----------------------------------------------------------------------
@pytest.fixture
def host(request):
    """
    Sobrescreve (ou complementa) o fixture ``host`` interno do
    pytest‑testinfra.  Ele aceita dois modos:

    1️⃣  Se o teste foi parametrizado com um nome de host (ex.: ``@pytest.mark.parametrize('host', ['myhost'])``)
       a string é convertida em um objeto ``testinfra.host.Host`` usando o plugin
       ``ansible`` (conexão via SSH/paramiko).

    2️⃣  Se não houver parametrização, o fixture devolve o host “local” (``testinfra.get_host('local://')``).

    O parâmetro ``--ansible-inventory`` já foi propagado para a variável de ambiente
    ``ANSIBLE_INVENTORY`` (você viu isso na fixture ``inventory`` acima), então
    basta usar o esquema ``ansible://<nome>?inventory=<caminho>``.
    """
    # ①  Verifica se o teste especificou explicitamente um nome de host
    param = getattr(request, "param", None)

    if isinstance(param, str):
        # O nome pode ser “local” ou o nome real de um host do inventário.
        # Montamos a URL de conexão usando o plugin ``ansible``.
        inv_path = os.getenv("ANSIBLE_INVENTORY", "inventario.txt")
        # Se for “local” usamos o backend local do testinfra (sem SSH).
        if param == "local":
            return testinfra.get_host("local://")
        # Caso contrário usamos o backend Ansible.
        url = f"ansible://{param}?inventory={inv_path}"
        return testinfra.get_host(url)

    # ②  Sem parametrização explícita → fallback para “local”.
    return testinfra.get_host("local://")