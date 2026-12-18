"""Controles locais antes de commit e de merge (substitui a CI do GitHub na conta de trabalho).

Roda pelos ganchos .githooks/pre-commit e .githooks/pre-merge-commit. Sem IA e sem rede.
1. Arquivos que entram no commit: só tipos esperados, nada de planilha, .env ou dado fora das
   pastas públicas (data/master.csv, data/base_macro/, data/indicadores/).
2. Texto em UTF-8.
3. Suíte de testes: python -m pytest -q.
Saída 1 se algo falhar (o Git não grava o commit nem o merge).
"""
from __future__ import annotations

import subprocess
import sys
from pathlib import PurePosixPath

PERMITIDOS_EM_DATA = ("data/master.csv", "data/.gitkeep", "data/base_macro/", "data/indicadores/")
EXTENSOES_PROIBIDAS = {".xlsx", ".xlsm", ".xls", ".pdf", ".docx", ".pptx", ".parquet", ".pkl", ".db", ".sqlite"}
NOMES_PROIBIDOS = {".env", "lakehouse_sources.json"}
TEXTO = {".py", ".md", ".txt", ".csv", ".json", ".yml", ".yaml", ".html", ".js", ".css", ".toml", ".cfg", ".ini", ""}


def arquivos_no_commit() -> list[str]:
    saida = subprocess.run(
        ["git", "diff", "--cached", "--name-only", "--diff-filter=ACMR"],
        capture_output=True, text=True, check=True,
    ).stdout
    return [linha for linha in saida.splitlines() if linha]


def problemas_de_arquivo(caminhos: list[str]) -> list[str]:
    erros = []
    for caminho in caminhos:
        p = PurePosixPath(caminho)
        if p.name in NOMES_PROIBIDOS or p.suffix.lower() in EXTENSOES_PROIBIDAS:
            erros.append(f"{caminho}: tipo de arquivo que não entra no Git deste projeto")
        if caminho.startswith("data/") and not caminho.startswith(PERMITIDOS_EM_DATA):
            erros.append(f"{caminho}: dado fora das pastas públicas de data/")
        if p.suffix.lower() in TEXTO and p.suffix.lower() != ".gz":
            conteudo = subprocess.run(["git", "show", f":{caminho}"], capture_output=True).stdout
            try:
                conteudo.decode("utf-8")
            except UnicodeDecodeError:
                erros.append(f"{caminho}: não está em UTF-8")
    return erros


def main() -> int:
    erros = problemas_de_arquivo(arquivos_no_commit())
    for erro in erros:
        print(f"[verificar] {erro}", file=sys.stderr)
    if erros:
        return 1
    testes = subprocess.run([sys.executable, "-m", "pytest", "-q"])
    if testes.returncode != 0:
        print("[verificar] a suíte de testes falhou; commit/merge não gravado", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
