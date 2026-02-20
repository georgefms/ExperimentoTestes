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

