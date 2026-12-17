#!/usr/bin/env bash
#
# Установка NFO Manager в домашний каталог пользователя (~/.local).
# Копирует собранный бинарник (если есть), набор иконок hicolor
# и .desktop-файл, после чего обновляет кэши иконок и меню.

set -euo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
APP_ID="nfo_manager"
APP_NAME="NFO Manager"

PREFIX="${PREFIX:-$HOME/.local}"
DATA_HOME="${XDG_DATA_HOME:-$PREFIX/share}"
BIN_DIR="$PREFIX/bin"
ICON_ROOT="$DATA_HOME/icons/hicolor"
APPS_DIR="$DATA_HOME/applications"

SRC_ICONS="$ROOT_DIR/assets/icons/hicolor"
SRC_DESKTOP="$ROOT_DIR/assets/nfo_manager.desktop"
SRC_BIN="$ROOT_DIR/dist/nfo_manager"

if [ ! -d "$SRC_ICONS" ] || [ ! -f "$SRC_DESKTOP" ]; then
    echo "Ошибка: не найден набор иконок или .desktop-файл в $ROOT_DIR/assets" >&2
    exit 1
fi

echo "Установка $APP_NAME в $PREFIX"

# --- бинарник ---------------------------------------------------------------
BIN_INSTALLED=0
if [ -f "$SRC_BIN" ]; then
    install -Dm755 "$SRC_BIN" "$BIN_DIR/nfo_manager"
    BIN_INSTALLED=1
    echo "  бинарник: $BIN_DIR/nfo_manager"
elif command -v nfo_manager >/dev/null 2>&1; then
    echo "  бинарник: используется $(command -v nfo_manager)"
else
    echo "  бинарник не найден: соберите его через ./build.sh" >&2
    echo "  иконки и меню будут установлены, но пункт меню может не запуститься" >&2
fi

# --- иконки -----------------------------------------------------------------
for size_dir in "$SRC_ICONS"/*x*/; do
    size="$(basename "$size_dir")"
    install -Dm644 "$size_dir/apps/nfo_manager.png" \
        "$ICON_ROOT/$size/apps/nfo_manager.png"
done
install -Dm644 "$SRC_ICONS/scalable/apps/nfo_manager.svg" \
    "$ICON_ROOT/scalable/apps/nfo_manager.svg"
echo "  иконки: $ICON_ROOT"

# --- .desktop ---------------------------------------------------------------
install -Dm644 "$SRC_DESKTOP" "$APPS_DIR/nfo_manager.desktop"
echo "  меню: $APPS_DIR/nfo_manager.desktop"

# --- кэши -------------------------------------------------------------------
if command -v xdg-icon-resource >/dev/null 2>&1; then
    xdg-icon-resource forceupdate --theme hicolor >/dev/null 2>&1 || true
elif [ -f "$ICON_ROOT/index.theme" ] && command -v gtk-update-icon-cache >/dev/null 2>&1; then
    gtk-update-icon-cache -f -t "$ICON_ROOT" >/dev/null 2>&1 || true
fi
if command -v update-desktop-database >/dev/null 2>&1; then
    update-desktop-database "$APPS_DIR" >/dev/null 2>&1 || true
fi

echo "Готово."
if [ "$BIN_INSTALLED" = 1 ]; then
    case ":$PATH:" in
        *":$BIN_DIR:"*) ;;
        *)
            echo "Добавьте $BIN_DIR в PATH, чтобы команда nfo_manager была доступна."
            ;;
    esac
fi
