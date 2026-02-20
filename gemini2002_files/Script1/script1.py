import pytest

# Testes para as Máquinas Remotas (Clientes/File Daemons)
def test_bareos_client_package_installed(host):
    """Verifica se o pacote do cliente Bareos está instalado."""
    pkg = host.package("bareos-client")
    assert pkg.is_installed

def test_bareos_fd_service_running_and_enabled(host):
    """Valida se o File Daemon está ativo e habilitado no boot."""
    service = host.service("bareos-fd")
    assert service.is_running
    assert service.is_enabled

def test_bareos_fd_port_listening(host):
    """Testa se a porta padrão do File Daemon (9102) está aberta."""
    socket = host.socket("tcp://0.0.0.0:9102")
    assert socket.is_listening

def test_bareos_config_permissions(host):
    """Garante que os arquivos de configuração pertencem ao usuário bareos."""
    config = host.file("/etc/bareos/bareos-fd.d/director/bareos-dir.conf")
    assert config.exists
    assert config.user == "bareos"
    assert config.group == "bareos"

# Testes específicos para o Servidor (Director)
# Nota: Estes testes devem ser executados apontando para o host 'server-bareos'
@pytest.mark.server
def test_bareos_dir_service_running(host):
    """Valida se o serviço Director está ativo no servidor."""
    # Como o serviço é reiniciado na task 33, verificamos sua integridade
    service = host.service("bareos-dir")
    assert service.is_running
    assert service.is_enabled

@pytest.mark.server
def test_bareos_dir_port_listening(host):
    """Testa se a porta do Director (9103) está aceitando conexões."""
    socket = host.socket("tcp://0.0.0.0:9103")
    assert socket.is_listening

def test_nftables_rules_applied(host):
    """Verifica se a regra de firewall para o Bareos foi inserida."""
    # Verifica se o comentário inserido na task 8 existe no ruleset ativo
    cmd = host.run("nft list ruleset")
    assert "bareos communication" in cmd.stdout