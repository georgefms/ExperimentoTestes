#!/usr/bin/env python
# -*- coding: utf-8 -*-

"""
Testinfra suite that validates the resilience of a Bareos installation
after the provisioning playbook has been applied.

Cenários cobertos:
  • F1 - Regra de firewall (nftables) ausente ou bloqueando portas 9102/9103
  • F2 - Permissões incorretas nos arquivos de configuração do client
  • F3 - Erro de sintaxe nos arquivos gerados (FileSet/Job)
  • F4 - Inconsistência de nome entre cliente e diretor
  • F5 - Serviço Bareos (fd ou dir) não está ativo
"""

## Erro identificado: a Fixture que identifica o papel do host (cliente ou servidor) não consegue distinguir corretamente, pois ambos os hosts possuem os diretórios de configuração do director e do file daemon. Isso ocorre porque o host que é servidor também tem o diretório de configuração do file daemon.

import pytest
import re

# ----------------------------------------------------------------------
# Helpers comuns
# ----------------------------------------------------------------------


def _file_contains(host, path, pattern):
    """
    Retorna True se o conteúdo do arquivo contiver o padrão regex fornecido.
    """
    f = host.file(path)
    if not f.exists:
        return False
    return re.search(pattern, f.content_string, re.MULTILINE) is not None


def _service_is_running(host, name):
    """
    Verifica se o serviço está ativo e habilitado.
    """
    svc = host.service(name)
    return svc.is_running and svc.is_enabled


# ----------------------------------------------------------------------
# Fixtures para distinguir cliente x servidor
# ----------------------------------------------------------------------


@pytest.fixture(scope="module")
def role(host):
    """
    Detecta se o host é cliente (bareos-fd) ou diretor (bareos-dir) a partir
    de arquivos típicos.  Retorna a string “client” ou “server”.
    """
    # Cliente tem o diretório de configuração do file daemon
    
    # Diretor tem o diretório de configuração do director
    if host.file("/etc/bareos/bareos-dir.d").exists:
        return "server"
    # Cliente tem o diretório de configuração do file daemon
    if host.file("/etc/bareos/bareos-fd.d").exists:
        return "client"
    # Fallback – não é um host Bareos conhecido
    return "unknown"


# ----------------------------------------------------------------------
# -------------------------- CLIENT TESTS ----------------------------
# ----------------------------------------------------------------------


@pytest.mark.client
def test_fd_service_running(host, role):
    """
    F5 - O daemon do File Daemon (bareos-fd) deve estar ativo e habilitado.
    """
    assert role == "client", "Este teste só se aplica a hosts cliente"
    assert _service_is_running(host, "bareos-fd"), "bareos-fd não está em execução ou não habilitado"


@pytest.mark.client
def test_fd_config_file_permissions(host, role):
    """
    F2 - O arquivo de configuração que aponta para o diretor precisa ser
    legível pelo usuário `bareos` (rw for owner, r for group/others).
    """
    assert role == "client", "Este teste só se aplica a hosts cliente"
    cfg = host.file("/etc/bareos/bareos-fd.d/director/bareos-dir.conf")
    assert cfg.exists, "Config file /etc/bareos/bareos-fd.d/director/bareos-dir.conf não encontrado"
    # proprietário e permissões mínimas de leitura
    assert cfg.user == "bareos", f"Proprietário deve ser 'bareos', encontrado: {cfg.user}"
    assert cfg.group == "bareos", f"Grupo deve ser 'bareos', encontrado: {cfg.group}"
    # 0o640 = rw-r-----  → usuário pode ler, grupo pode ler
    assert cfg.mode >= 0o640, f"Permissões insuficientes: {oct(cfg.mode)} (precisa ser >= 0640)"


@pytest.mark.client
def test_fd_can_read_its_own_config(host, role):
    """
    Complemento ao teste acima: executa `cat` como o usuário `bareos`
    para garantir que a leitura realmente funciona.
    """
    assert role == "client", "Este teste só se aplica a hosts cliente"
    cmd = host.run("sudo -u bareos cat /etc/bareos/bareos-fd.d/director/bareos-dir.conf")
    assert cmd.rc == 0, f"bareos-fd não consegue ler sua configuração: {cmd.stderr}"


@pytest.mark.client
def test_fd_config_syntax(host, role):
    """
    F3 - Verifica sintaxe usando o próprio binário de validação.
    O código de retorno deve ser 0 (sucesso). Qualquer erro de parsing será capturado.
    """
    assert role == "client", "Este teste só se aplica a hosts cliente"
    cmd = host.run("bareos-fd -t")
    assert cmd.rc == 0, f"Sintaxe da configuração do File Daemon inválida: {cmd.stderr}"


@pytest.mark.client
def test_nftables_rule_ports_allowed(host, role):
    """
    F1 - As regras nftables devem conter exceção permitindo tráfego TCP
    de/para o diretório (portas 9102 e 9103). Caso a porta exista mas esteja
    bloqueada, o teste falha explicitamente.
    """
    assert role == "client", "Este teste só se aplica a hosts cliente"
    # 1) Verifica se as portas estão realmente escutando
    for port in (9102, 9103):
        sock = host.socket(f"tcp://0.0.0.0:{port}")
        assert sock.is_listening, f"Porta {port} não está escutando (bareos-fd falhou ao abrir)"

    # 2) Verifica a regra nftables (existe na cadeia INPUT da tabela inet filter)
    rc = host.run("nft list chain inet filter INPUT")
    assert rc.rc == 0, f"Falha ao listar regras nftables: {rc.stderr}"
    # Procura por “dport { 9102, 9103 } … accept”
    pattern = r"dport\s*\{\s*9102,\s*9103\s*\}.*accept"
    assert re.search(pattern, rc.stdout, re.IGNORECASE), (
        "Regra nftables que permite 9102/9103 não encontrada. "
        "Possível bloqueio de firewall (F1)."
    )


# ----------------------------------------------------------------------
# -------------------------- SERVER TESTS ----------------------------
# ----------------------------------------------------------------------


@pytest.mark.server
def test_dir_service_running(host, role):
    """
    F5 - O daemon do Director (bareos-dir) deve estar ativo e habilitado.
    """
    assert role == "server", "Este teste só se aplica a hosts servidor"
    assert _service_is_running(host, "bareos-dir"), "bareos-dir não está em execução ou não habilitado"


@pytest.mark.server
def test_dir_config_syntax(host, role):
    """
    F3 - Validação de sintaxe do diretor. Qualquer erro de
    processamento do FileSet, Job ou JobDefs será capturado aqui.
    """
    assert role == "server", "Este teste só se aplica a hosts servidor"
    cmd = host.run("bareos-dir -t")
    assert cmd.rc == 0, f"Sintaxe da configuração do Director inválida: {cmd.stderr}"


@pytest.mark.server
def test_fileset_contains_valid_path(host, role):
    """
    F3 - Cada FileSet gerado deve conter o caminho definido
    (`file_set` - ex.: "/etc") entre aspas. Este teste verifica
    que o placeholder foi substituído corretamente.
    """
    assert role == "server", "Este teste só se aplica a hosts servidor"
    fileset_dir = host.file("/etc/bareos/bareos-dir.d/fileset")
    assert fileset_dir.is_directory, "Diretório de Filesets não encontrado"

    # Busca por qualquer arquivo de Fileset que contenha o caminho desejado
    # (ex.: "/etc" – nome definido no inventário)
    pattern_path = r'"\s*/etc\s*"'
    for f in fileset_dir.listdir():
        if f.is_file:
            content = f.content_string
            if re.search(pattern_path, content):
                # Encontrou pelo menos um FileSet com caminho correto → OK
                return
    pytest.fail("Nenhum FileSet contém o caminho '/etc' (erro de replace – F3)")


@pytest.mark.server
def test_job_definition_consistency(host, role):
    """
    F4 - Cada job deve referenciar o cliente correto (ex.: “client1-fd”) e
    conter o agendamento indicado (`agenda`). O teste lê todos os arquivos
    de jobs e verifica se o nome do cliente está presente e se a agenda (schedule)
    corresponde ao esperado.
    """
    assert role == "server", "Este teste só se aplica a hosts servidor"
    job_dir = host.file("/etc/bareos/bareos-dir.d/job")
    assert job_dir.is_directory, "Diretório de jobs não encontrado"

    # Exemplo de verificação genérica:
    #  - Nome do cliente no job:  Client = "hostname-fd"
    #  - Agenda:               Schedule = "Config" (ou outro valor do inventário)
    for job in job_dir.listdir():
        if not job.is_file:
            continue
        content = job.content_string

        # Verifica presença de "Client ="
        client_match = re.search(r'Client\s*=\s*"([^"]+)"', content)
        assert client_match, f"Job {job.path} não contém definição de Client"

        client_name = client_match.group(1)
        # Verifica se o cliente efetivamente tem um arquivo de definição em /etc/bareos/bareos-dir.d/client/
        client_def = host.file(f"/etc/bareos/bareos-dir.d/client/{client_name}.conf")
        assert client_def.exists, (
            f"Job {job.path} referencia cliente desconhecido '{client_name}'. "
            "Possível inconsistência de nome (F4)."
        )

        # Verifica agenda (schedule). No inventário a agenda é 'Config' neste exemplo.
        agenda_match = re.search(r'Schedule\s*=\s*"([^"]+)"', content)
        if agenda_match:
            schedule_name = agenda_match.group(1)
            # Validação simples: agenda deve constar na lista de schedules conhecidos.
            # Em um ambiente real você poderia ler /etc/bareos/bareos-dir.d/schedule/
            known_schedules = {"Config", "Web", "Email"}
            assert schedule_name in known_schedules, (
                f"Job {job.path} usa schedule desconhecido '{schedule_name}'."
            )
        else:
            # Caso o arquivo use a macro “mod” que será substituída – verificação de placeholder
            assert "mod" not in content, (
                f"Job {job.path} ainda contém placeholder 'mod' não substituído (F3)."
            )


@pytest.mark.server
def test_nftables_rule_ports_allowed_on_server(host, role):
    """
    F1 - O servidor também deve ter a regra nftables que aceita tráfego de / para
    as portas 9102 (FD) e 9103 (DIR). Mesmo que o cliente já tenha a regra, o
    servidor precisa refletir o mesmo comportamento.
    """
    assert role == "server", "Este teste só se aplica a hosts servidor"
    rc = host.run("nft list chain inet filter INPUT")
    assert rc.rc == 0, f"Falha ao listar regras nftables no servidor: {rc.stderr}"
    pattern = r"dport\s*\{\s*9102,\s*9103\s*\}.*accept"
    assert re.search(pattern, rc.stdout, re.IGNORECASE), (
        "Regra nftables que permite 9102/9103 não encontrada no servidor (F1)."
    )


# ----------------------------------------------------------------------
# ---------------------------------------------------------------

