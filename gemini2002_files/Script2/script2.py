import pytest
## A ia gerou vários campos com erros do tipo: [cite: 3], que parecem ser placeholders para referências.
## A ia gerou uma variavel client_nodename, mas o valor é um exemplo e deve ser ajustado conforme o inventário real. Exigindo interação do usuário para definir o valor correto.

# Definição de variáveis baseadas no inventário e playbook
# Em um cenário real, estas poderiam ser carregadas de um arquivo vars ou passadas via CLI
CLIENT_NODENAME = "vbox-node01" # Exemplo de nodename do host 192.168.1.7
AGENDA = "Config"
FILE_SET_PATH = "/etc"

@pytest.mark.parametrize("service_name", [
    ("bareos-dir"),
    ("bareos-sd"),
])
def test_server_services_running(host, service_name):
    """Verifica se os serviços do servidor estão ativos e habilitados."""
    service = host.service(service_name)
    assert service.is_running
    assert service.is_enabled

def test_bareos_config_permissions(host):
    """
    Valida se as permissões dos arquivos estão restritas ao usuário bareos.
    Atende ao requisito de restrição de escrita/leitura.
    """
    config_dirs = [
        "/etc/bareos/bareos-dir.d/client/",
        "/etc/bareos/bareos-dir.d/job/",
        "/etc/bareos/bareos-dir.d/fileset/",
        "/etc/bareos/bareos-dir.d/jobdefs/"
    ]
    
    for directory in config_dirs:
        dir_info = host.file(directory)
        assert dir_info.user == "bareos" 
        assert dir_info.group == "bareos" 
        # Garante que outros (others) não tenham acesso
        assert dir_info.mode == 0o750 

def test_client_configuration_content(host):
    """
    Verifica se o arquivo do cliente contém o nome de identidade correto.
    Extraído da lógica dos passos 11 e 12 do playbook.
    """
    client_conf = host.file(f"/etc/bareos/bareos-dir.d/client/{CLIENT_NODENAME}-fd.conf") 
    
    assert client_conf.exists
    assert client_conf.user == "bareos" 
    # Verifica se o replace de 'default-fd' para o nome real funcionou
    assert client_conf.contains(f"Name = {CLIENT_NODENAME}-fd") 
    # Verifica se o IP foi substituído corretamente (exemplo 192.168.1.7)
    assert client_conf.contains("Address = 192.168.1.7") 

def test_job_and_fileset_logic(host):
    """
    Valida a consistência dos blocos de Job e FileSet.
    Atende à verificação de substituição de conteúdo (Passos 16, 22 e 23).
    """
    job_file = host.file(f"/etc/bareos/bareos-dir.d/job/job{CLIENT_NODENAME}{AGENDA}.conf") 
    fileset_file = host.file(f"/etc/bareos/bareos-dir.d/fileset/File{CLIENT_NODENAME}{AGENDA}.conf") 

    assert job_file.exists
    assert job_file.contains(f'Client = "{CLIENT_NODENAME}-fd"') 
    
    assert fileset_file.exists
    # Valida se o path do backup foi inserido corretamente (Passo 23)
    assert fileset_file.contains(f'File = {FILE_SET_PATH}') 

def test_bareos_syntax_check(host):
    """
    Garante que as substituições do módulo 'replace' não geraram erros de sintaxe.
    Executa o binário do Bareos em modo de teste.
    """
    # O comando bareos-dir -t valida todos os arquivos de configuração
    check_syntax = host.run("bareos-dir -t")
    assert check_syntax.rc == 0, f"Erro de sintaxe no Bareos: {check_syntax.stderr}"