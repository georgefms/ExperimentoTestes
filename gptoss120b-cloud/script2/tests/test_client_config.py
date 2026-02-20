# tests/test_client_config.py
import re
import pytest


def _assert_owner_and_private(file_obj):
    assert file_obj.user == "bareos", f"{file_obj.path} não pertence ao usuário 'bareos'"
    assert file_obj.group == "bareos", f"{file_obj.path} não pertence ao grupo 'bareos'"
    # 0o077 = bits de group + others
    assert (file_obj.mode & 0o077) == 0, (
        f"{file_obj.path} tem permissões excessivas: {oct(file_obj.mode)}"
    )


def test_director_communication_files(host):
    """
    Cada cliente deve possuir, dentro de
    ``/etc/bareos/bareos-fd.d/director/``, o(s) arquivo(s) de
    comunicação com o director (bareos‑dir.conf, bareos‑mon.conf, …).

    O teste garante:
    * existência;
    * dono/permissões corretas;
    * presença do nome de identidade (hostname‑fd) no conteúdo.
    """
    conf_dir = "/etc/bareos/bareos-fd.d/director"
    if not host.file(conf_dir).exists:
        pytest.skip(f"Diretório {conf_dir} não existe neste host")

    files = host.check_output(
        f"ls -1 {conf_dir}/*.conf 2>/dev/null || true",
        warn=True,
    ).stdout.splitlines()

    # Esperamos, ao menos, o arquivo “bareos-dir.conf”.
    assert files, f"Nenhum *.conf encontrado em {conf_dir}"

    # Nome do host (identidade) – usado nos arquivos de comunicação.
    hostname = host.check_output("hostname -s", warn=True).stdout.strip()

    for fpath in files:
        f = host.file(fpath)

        # ----- permissões -----
        _assert_owner_and_private(f)

        # ----- conteúdo -----
        content = f.content_string

        # O arquivo deve conter algo como:  Name = "<hostname>-fd"
        # (a sintaxe exata depende do template, mas a presença do hostname é essencial)
        assert re.search(
            rf'"{re.escape(hostname)}-fd"', content
        ), f"{fpath} não contém a identidade esperada '{hostname}-fd'"

        # Não deve conter o placeholder “default-fd”.
        assert "default-fd" not in content, f"{fpath} ainda contém o placeholder 'default-fd'"

        # Checagem simples de chaves balanceadas (evita que o replace tenha quebrado)
        assert content.count("{") == content.count("}"), f"{fpath} tem chaves desbalanceadas"
