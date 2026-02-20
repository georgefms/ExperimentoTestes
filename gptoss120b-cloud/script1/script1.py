#!/usr/bin/env python3
# -*- coding: utf-8 -*-

"""
Testinfra suite for validating Bareos client installation.

Requisitos verificados:
  1. Pacote `bareos-client` instalado.
  2. Serviços `bareos-fd` e `bareos-dir` habilitados e em execução.
  3. Portas TCP 9102 e 9103 em estado LISTEN (aceitando conexões).
"""

import pytest


# ----------------------------------------------------------------------
# 1️⃣ Pacote bareos‑client
# ----------------------------------------------------------------------
def test_bareos_client_package_installed(host):
    """
    Verifica se o pacote 'bareos-client' está presente e instalado.
    """
    pkg = host.package("bareos-client")
    assert pkg.is_installed, "O pacote 'bareos-client' não está instalado"


# ----------------------------------------------------------------------
# 2️⃣ Serviços (bareos-fd e bareos-dir)
# ----------------------------------------------------------------------
@pytest.mark.parametrize("service_name", ["bareos-fd", "bareos-dir"])
def test_bareos_service_enabled_and_running(host, service_name):
    """
    Garante que o serviço Bareos esteja habilitado (enabled) e ativo (running).
    """
    svc = host.service(service_name)
    assert svc.is_enabled, f"Serviço '{service_name}' não está habilitado"
    assert svc.is_running, f"Serviço '{service_name}' não está em execução"


# ----------------------------------------------------------------------
# 3️⃣ Portas TCP 9102 e 9103
# ----------------------------------------------------------------------
@pytest.mark.parametrize("port", [9102, 9103])
def test_bareos_port_listening(host, port):
    """
    Confirma que a porta TCP especificada está em listening.
    O socket é testado em 0.0.0.0 (qualquer interface), o que cobre o bind padrão
    realizado pelo Bareos (pode ser 127.0.0.1 ou IP da rede).
    """
    socket = host.socket(f"tcp://0.0.0.0:{port}")
    assert socket.is_listening, f"Porta TCP {port} não está em listening"


# ----------------------------------------------------------------------
# (Opcional) Verificação do usuário/groupo Bareos
# ----------------------------------------------------------------------
def test_bareos_user_exists(host):
    """
    Opcional: verifica se o usuário e grupo 'bareos' existem no sistema.
    """
    user = host.user("bareos")
    assert user.exists, "Usuário 'bareos' não existe"
    assert user.group == "bareos", "Usuário 'bareos' não pertence ao grupo 'bareos'"


# ----------------------------------------------------------------------
# End of test suite
# ----------------------------------------------------------------------
