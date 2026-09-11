#!/bin/bash

set -e

APP_NAME="suporte-linux"
VERSION="0.3.0"
ENTRY_POINT="main.py"


EXECUTABLE_NAME="${APP_NAME}-v${VERSION}"

echo "==> Iniciando build do ${APP_NAME} (v${VERSION})..."

pip install pyinstaller --quiet

# Limpa builds anteriores
rm -rf build dist "${EXECUTABLE_NAME}.spec"

pyinstaller --noconfirm \
            --onefile \
            --windowed \
            --name "${EXECUTABLE_NAME}" \
            "${ENTRY_POINT}"

chmod +x "dist/${EXECUTABLE_NAME}"

echo ""
echo "=========================================="
echo " Build concluído com sucesso!"
echo " Executável gerado em: dist/${EXECUTABLE_NAME}"
echo "=========================================="