#!/bin/bash

# Совместимый вход: сборка выполняется в build_macos.command.
exec bash "$(cd "$(dirname "$0")" && pwd)/build_macos.command" "$@"
