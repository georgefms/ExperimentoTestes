#!/bin/sh

DIST=Debian_13
RELEASE=current
URL=http://download.bareos.org/$RELEASE/$DIST

# 2. Instala dependências necessárias para o script do Bareos
apt-get update
apt-get install -y wget curl gnupg

# 3. Baixa o script oficial de configuração de repositório
wget -q $URL/add_bareos_repositories.sh

# 4. Executa o script (ele criará a chave em /etc/apt/keyrings e a source em /etc/apt/sources.list.d/bareos.sources)
chmod +x add_bareos_repositories.sh
sh ./add_bareos_repositories.sh

# 5. Instalação final
apt-get update
apt-get install -y bareos-client
