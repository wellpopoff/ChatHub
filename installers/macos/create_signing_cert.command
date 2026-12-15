#!/bin/bash

# Chat Hub — локальный самоподписанный сертификат для стабильной подписи.
#
# Зачем: macOS привязывает разрешения TCC (микрофон, камера, запись экрана) к
# code identity приложения. У ad-hoc подписи identity меняется при каждой
# пересборке, и разрешения приходится выдавать заново. Сертификат даёт
# стабильную identity, и разрешения переживают обновления.
#
# Запуск:
#   bash installers/macos/create_signing_cert.command
#
# Сертификат создаётся только в вашей связке ключей (login.keychain-db),
# никуда не отправляется и не коммитится.

set -e

NAME="${CHATHUB_SIGN_IDENTITY:-ChatHub Local Signing}"
KEYCHAIN="$HOME/Library/Keychains/login.keychain-db"
PASSWORD="chathub-local"

if security find-identity -v -p codesigning 2>/dev/null | grep -Fq "\"$NAME\""; then
    echo "Сертификат «$NAME» уже есть:"
    security find-identity -v -p codesigning | grep -F "\"$NAME\""
    exit 0
fi

WORK="$(mktemp -d)"
trap 'rm -rf "$WORK"' EXIT

echo "Создание сертификата «$NAME»..."
openssl req -x509 -newkey rsa:2048 -sha256 -days 3650 -nodes \
    -keyout "$WORK/key.pem" -out "$WORK/cert.pem" \
    -subj "/CN=$NAME/O=ChatHub/C=RU" \
    -addext "basicConstraints=critical,CA:true" \
    -addext "keyUsage=critical,digitalSignature" \
    -addext "extendedKeyUsage=critical,codeSigning" >/dev/null 2>&1

openssl pkcs12 -export -out "$WORK/cert.p12" \
    -inkey "$WORK/key.pem" -in "$WORK/cert.pem" \
    -name "$NAME" -passout "pass:$PASSWORD" >/dev/null 2>&1

echo "Импорт в login.keychain-db..."
security import "$WORK/cert.p12" -k "$KEYCHAIN" -P "$PASSWORD" \
    -T /usr/bin/codesign -T /usr/bin/security -A >/dev/null

echo "Доверие сертификату (может потребоваться пароль/подтверждение)..."
security add-trusted-cert -r trustRoot -k "$KEYCHAIN" "$WORK/cert.pem"

echo ""
echo "Готово:"
security find-identity -v -p codesigning | grep -F "\"$NAME\"" || {
    echo "ОШИБКА: сертификат не появился среди identities."
    exit 1
}
echo ""
echo "Пересоберите приложение: bash installers/macos/build_macos.command"
