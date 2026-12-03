"""
Gera a linha de um usuário para a variável APP_USERS.

Uso:
    python manage_users.py <usuario> <admin|viewer>

A senha é pedida sem aparecer na tela. Copie a linha impressa para APP_USERS no Railway
(uma linha por usuário, ou várias separadas por ";").
"""

import getpass
import sys

from werkzeug.security import generate_password_hash

ROLES = ("admin", "viewer")


def main() -> None:
    if len(sys.argv) != 3 or sys.argv[2] not in ROLES:
        print(__doc__.strip())
        sys.exit(1)

    username, role = sys.argv[1].strip().lower(), sys.argv[2]
    if not username or ":" in username or ";" in username:
        sys.exit("Usuário inválido: não use ':' nem ';'.")

    password = getpass.getpass("Senha: ")
    if len(password) < 10:
        sys.exit("Use uma senha com pelo menos 10 caracteres.")
    if getpass.getpass("Repita a senha: ") != password:
        sys.exit("As senhas não conferem.")

    print(f"{username}:{role}:{generate_password_hash(password)}")


if __name__ == "__main__":
    main()
