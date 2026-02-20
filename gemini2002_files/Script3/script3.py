import pytest

# --- TESTES PARA AS MAQUINAS REMOTAS (CLIENTES) ---

def test_bareos_fd_service_and_perms(host):
    """
    Testa se o serviço roda E se tem permissão de leitura na config.
    Injeção de falha: Bareos rodando mas sem acesso ao arquivo (Task 7).
    """
    service = host.service("bareos-fd")
    conf_file = host.file("/etc/bareos/bareos-fd.d/director/bareos-dir.conf")
    
    assert service.is_running
    assert service.is_enabled
    assert conf_file.exists
    assert conf_file.user == "bareos"
    # Falha se o binário não conseguir ler a config por erro de permissão (Task 7)
    assert conf_file.mode == 0o640 or conf_file.mode == 0o600

def test_nftables_communication_rule(host):
    """
    Valida se a regra do nftables (Task 8) está realmente ativa para o IP do Servidor.
    """
    # IP do server-bareos definido no inventário
    server_ip = "192.168.1.6"
    ruleset = host.check_output("nft list ruleset")
    
    # Verifica se existe a regra permitindo o tráfego vindo especificamente do servidor
    assert f"ip saddr {server_ip}" in ruleset
    assert "tcp dport { 9102, 9103 }" in ruleset
    assert "accept" in ruleset

# --- TESTES PARA O SERVER-BAREOS ---

@pytest.mark.parametrize("config_path", [
    "/etc/bareos/bareos-dir.d/client/",
    "/etc/bareos/bareos-dir.d/job/",
    "/etc/bareos/bareos-dir.d/fileset/"
])
def test_bareos_config_syntax_integrity(host, config_path):
    """
    Valida se as manipulações de 'replace' (Tasks 11-31) não corromperam a sintaxe.
    Utiliza o próprio binário do Bareos para validar a configuração.
    """
    # Verifica se o comando de check de configuração passa
    # Se um 'replace' falhou ou gerou lixo, este comando retornará erro.
    check_cmd = host.run("bareos-dir -t")
    assert check_cmd.rc == 0, f"Erro de sintaxe na config Bareos: {check_cmd.stderr}"

def test_fileset_path_injection(host):
    """
    Verifica se o caminho do FileSet (Task 23) foi injetado corretamente.
    """
    # Exemplo para a máquina 192.168.1.7 cujo nodename deve ser validado
    # Este teste busca o conteúdo substituído pela Task 23
    fileset_conf = host.file("/etc/bareos/bareos-dir.d/fileset/").list()
    for f in fileset_conf:
        content = host.file(f"/etc/bareos/bareos-dir.d/fileset/{f}").content_string
        # Falha se o placeholder "/path" ainda existir (erro de replace)
        assert '"/path"' not in content
        # Valida se o conteúdo do inventário foi aplicado (ex: /etc)
        assert '"/etc"' in content

def test_socket_binding(host):
    """
    Garante que o Bareos está escutando na interface correta, não apenas em localhost.
    """
    socket = host.socket("tcp://0.0.0.0:9102")
    assert socket.is_listening