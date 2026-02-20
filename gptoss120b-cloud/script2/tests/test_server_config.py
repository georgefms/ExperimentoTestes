# tests/test_server_config.py
import re
import pytest


# ----------------------------------------------------------------------
# Helpers
# ----------------------------------------------------------------------
def _assert_owner_and_private(file_obj):
    """
    Verifica:
    - usuário = bareos
    - grupo = bareos
    - permissão para group/others = 0 (=> modo 0600)
    """
    assert file_obj.user == "bareos", f"{file_obj.path} não pertence a user 'bareos'"
    assert file_obj.group == "bareos", f"{file_obj.path} não pertence ao group 'bareos'"
    # modo retornado como inteiro octal (ex.: 0o600)
    # 0o077 = bits de group + others
    assert (file_obj.mode & 0o077) == 0, (
        f"{file_obj.path} tem permissões excessivas: {oct(file_obj.mode)}"
    )


def _assert_balanced_braces(content, path):
    """
    Simples verificação de sintaxe: número de { igual a número de }.
    """
    assert content.count("{") == content.count("}"), f"{path} tem chaves desbalanceadas"


def _assert_no_placeholders(content, path, placeholders):
    """
    Garante que nenhum dos placeholders ainda esteja presente.
    """
    for ph in placeholders:
        assert ph not in content, f"{path} ainda contém o placeholder '{ph}'"


# ----------------------------------------------------------------------
# 1 – Verificação global (quantidade de arquivos esperados)
# ----------------------------------------------------------------------
def test_number_of_client_fd_files(host, inventory):
    """
    Cada cliente deve gerar **um** arquivo ``*-fd.conf`` dentro de
    ``/etc/bareos/bareos-dir.d/client``.
    """
    client_dir = "/etc/bareos/bareos-dir.d/client"
    if not host.file(client_dir).exists:
        pytest.skip(f"Diretório {client_dir} inexistente neste host")

    files = host.check_output(
        f"ls -1 {client_dir}/*.conf 2>/dev/null || true",
        warn=True,
    ).stdout.splitlines()

    expected = len(inventory.get("maquinas_remotas", []))
    assert len(files) == expected, (
        f"Esperava {expected} arquivos client‑fd.conf, mas encontrei {len(files)}"
    )


def test_number_of_job_files(host, inventory):
    """
    Cada cliente tem **um** job normal +, opcionalmente, um job “BD”.
    """
    job_dir = "/etc/bareos/bareos-dir.d/job"
    if not host.file(job_dir).exists:
        pytest.skip(f"Diretório {job_dir} inexistente neste host")

    files = host.check_output(
        f"ls -1 {job_dir}/job*.conf 2>/dev/null || true",
        warn=True,
    ).stdout.splitlines()

    # cálculo esperado
    expected = 0
    for h in inventory.get("maquinas_remotas", []):
        hv = inventory["_meta"]["hostvars"][h]
        # job “normal” (agenda sempre definido no exemplo)
        expected += 1
        # job BD opcional
        if hv.get("agendaBD") == "BD" and hv.get("type"):
            expected += 1

    assert len(files) == expected, (
        f"Esperava {expected} arquivos job.conf, mas encontrei {len(files)}"
    )


def test_number_of_fileset_files(host, inventory):
    fileset_dir = "/etc/bareos/bareos-dir.d/fileset"
    if not host.file(fileset_dir).exists:
        pytest.skip(f"Diretório {fileset_dir} inexistente neste host")

    files = host.check_output(
        f"ls -1 {fileset_dir}/File*.conf 2>/dev/null || true",
        warn=True,
    ).stdout.splitlines()

    expected = len(inventory.get("maquinas_remotas", []))
    assert len(files) == expected, (
        f"Esperava {expected} filesets, mas encontrei {len(files)}"
    )


def test_number_of_jobdefs_files(host, inventory):
    jobdefs_dir = "/etc/bareos/bareos-dir.d/jobdefs"
    if not host.file(jobdefs_dir).exists:
        pytest.skip(f"Diretório {jobdefs_dir} inexistente neste host")

    files = host.check_output(
        f"ls -1 {jobdefs_dir}/Default*.conf 2>/dev/null || true",
        warn=True,
    ).stdout.splitlines()

    expected = 0
    for h in inventory.get("maquinas_remotas", []):
        hv = inventory["_meta"]["hostvars"][h]
        # jobdefs normal
        expected += 1
        # jobdefs BD opcional
        if hv.get("agendaBD") == "BD" and hv.get("type"):
            expected += 1

    assert len(files) == expected, (
        f"Esperava {expected} jobdefs, mas encontrei {len(files)}"
    )


# ----------------------------------------------------------------------
# 2 – Checagem de conteúdo e permissões individuais
# ----------------------------------------------------------------------
@pytest.mark.parametrize(
    "subdir, placeholder_map",
    [
        # ---------------- client‑fd ----------------
        (
            "/etc/bareos/bareos-dir.d/client",
            {
                "placeholders": ["default-fd", "10.222.1.141"],
                "client_regex": r'Client\s*=\s*".+?-fd"',
                "address_regex": r'Address\s*=\s*"[0-9]+\.[0-9]+\.[0-9]+\.[0-9]+"',
            },
        ),
        # ---------------- job (normal) ----------------
        (
            "/etc/bareos/bareos-dir.d/job",
            {
                "placeholders": ["client-fd", "client"],
                "client_regex": r'Client\s*=\s*".+?-fd"',
                "name_regex": r'Name\s*=\s*".+?"',
                "agenda_regex": r'Schedule\s*=\s*".+?"',
            },
        ),
        # ---------------- fileset ----------------
        (
            "/etc/bareos/bareos-dir.d/fileset",
            {
                "placeholders": ["client", r'"/path"'],
                "fileset_regex": r'FileSet\s*{[^}]*}',
                # a regex que procura o caminho que deve ter sido inserido
                "path_regex": r'File\s*=\s*".+?"',
            },
        ),
        # ---------------- jobdefs (normal) ----------------
        (
            "/etc/bareos/bareos-dir.d/jobdefs",
            {
                "placeholders": ["client-fd", "client", "mod"],
                "client_regex": r'Client\s*=\s*".+?-fd"',
                "name_regex": r'Name\s*=\s*".+?"',
                "schedule_regex": r'Schedule\s*=\s*".+?"',
            },
        ),
    ],
)
def test_configuration_files(host, subdir, placeholder_map):
    """
    Para *todos* os arquivos dentro do diretório indicado:
    *  verifica dono/permissões;
    *  garante que os placeholders foram removidos;
    *  garante a presença de expressões‑chave esperadas;
    *  valida que as chaves `{}` estão balanceadas.
    """
    if not host.file(subdir).exists:
        pytest.skip(f"Diretório {subdir} não existe neste host")

    files = host.check_output(
        f"ls -1 {subdir}/*.conf 2>/dev/null || true",
        warn=True,
    ).stdout.splitlines()

    # não há arquivos – nada a validar
    if not files:
        pytest.skip(f"Nenhum arquivo .conf encontrado em {subdir}")

    for fpath in files:
        f = host.file(fpath)

        # ----- permissões -----
        _assert_owner_and_private(f)

        # ----- conteúdo -----
        content = f.content_string

        # placeholders que NÃO devem mais aparecer
        _assert_no_placeholders(content, fpath, placeholder_map["placeholders"])

        # presença de expressões chave (dependendo do tipo)
        for key, regex in placeholder_map.items():
            if key in ("placeholders",):
                continue
            # Se a chave for opcional (ex.: schedule_regex só para jobdefs), ignore se não houver
            if regex:
                assert re.search(regex, content, re.MULTILINE), (
                    f"{fpath} não contém a expressão esperada: {key}"
                )

        # ----- sintaxe -----
        _assert_balanced_braces(content, fpath)


# ----------------------------------------------------------------------
# 3 – Verificação específica do *fileset*: caminho correto
# ----------------------------------------------------------------------
def test_fileset_contains_correct_path(host, hostvars):
    """
    Cada fileset deve conter o caminho ``file_set`` definido no inventário.
    Ex.:  file_set='"/etc"'  → a linha deve ter  File = "/etc"
    """
    fileset_dir = "/etc/bareos/bareos-dir.d/fileset"
    if not host.file(fileset_dir).exists:
        pytest.skip(f"Diretório {fileset_dir} não existe neste host")

    files = host.check_output(
        f"ls -1 {fileset_dir}/File*.conf 2>/dev/null || true",
        warn=True,
    ).stdout.splitlines()

    for fpath in files:
        f = host.file(fpath)
        content = f.content_string

        # Identifica o host a partir do nome do arquivo:
        #   File<hostname><agenda>.conf
        m = re.search(r"File(?P<host>[^.]+?)(?P<agenda>[^.]+?)\.conf$", fpath)
        assert m, f"Nome do fileset inesperado: {fpath}"
        host_name = m.group("host")

        # Procura o host no inventário
        host_entry = None
        for ip, vars_dict in hostvars.items():
            # ``ansible_nodename`` não está no inventário estático; usamos o
            # nome esperado (host_name) como chave de correspondência.
            # Se houver mais de um host com o mesmo nome a verificação falhará,
            # mas nos nossos testes cada host tem nome único.
            if vars_dict.get("ansible_nodename", host_name) == host_name:
                host_entry = vars_dict
                break
        # Caso não encontre, ainda assim usamos o próprio host_name como fallback.
        expected_path = host_entry.get("file_set", f'"{host_name}"') if host_entry else f'"{host_name}"'

        # O inventário já contém as aspas, ex.: '"/etc"', então removemos
        # aspas externas para comparar com a string dentro do arquivo.
        expected_path = expected_path.strip("'").strip('"')
        # Verifica se a linha File = "<caminho>" está presente.
        path_regex = rf'File\s*=\s*["\']{re.escape(expected_path)}["\']'
        assert re.search(path_regex, content), (
            f"{fpath} não contém o caminho esperado '{expected_path}'"
        )
