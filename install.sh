#!/usr/bin/env bash
#
# Установка NFO Manager в домашний каталог пользователя (~/.local).
# Копирует собранный бинарник (если есть), набор иконок hicolor,
# .desktop-файл и MIME-пакет, регистрирует ассоциацию .nfo,
# после чего обновляет кэши иконок и меню.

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
SRC_MIME="$ROOT_DIR/assets/nfo_manager-mime.xml"
SRC_BIN="$ROOT_DIR/dist/nfo_manager"
MIME_DIR="$DATA_HOME/mime"

# прежний обработчик .nfo — чтобы не перехватывать его без нужды
NFO_DEFAULT_BEFORE="$(xdg-mime query default text/x-nfo 2>/dev/null || true)"

if [ ! -d "$SRC_ICONS" ] || [ ! -f "$SRC_DESKTOP" ]; then
    echo "Ошибка: не найден набор иконок или .desktop-файл в $ROOT_DIR/assets" >&2
    exit 1
fi

echo "Установка $APP_NAME в $PREFIX"

# --- бинарник ---------------------------------------------------------------
BIN_INSTALLED=0
LAUNCH_BIN="nfo_manager"
if [ -f "$SRC_BIN" ]; then
    install -Dm755 "$SRC_BIN" "$BIN_DIR/nfo_manager"
    BIN_INSTALLED=1
    LAUNCH_BIN="$BIN_DIR/nfo_manager"
    echo "  бинарник: $BIN_DIR/nfo_manager"
elif command -v nfo_manager >/dev/null 2>&1; then
    LAUNCH_BIN="$(command -v nfo_manager)"
    echo "  бинарник: используется $LAUNCH_BIN"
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
# подставляем абсолютный путь к бинарнику, чтобы ассоциация работала
# даже если каталог установки отсутствует в PATH
LAUNCH_BIN_ESCAPED="$(printf '%s' "$LAUNCH_BIN" | sed 's/[&|\\]/\\&/g')"
DESKTOP_TMP="$(mktemp)"
# Exec допускает кавычки, а TryExec должен быть путём без них,
# иначе GLib считает .desktop-файл невалидным и скрывает приложение
sed -e "s|^Exec=.*|Exec=\"$LAUNCH_BIN_ESCAPED\" %f|" \
    -e "s|^TryExec=.*|TryExec=$LAUNCH_BIN_ESCAPED|" \
    "$SRC_DESKTOP" >"$DESKTOP_TMP"
install -Dm644 "$DESKTOP_TMP" "$APPS_DIR/nfo_manager.desktop"
rm -f "$DESKTOP_TMP"
echo "  меню: $APPS_DIR/nfo_manager.desktop"

# --- MIME и ассоциация .nfo -------------------------------------------------
if [ -f "$SRC_MIME" ]; then
    install -Dm644 "$SRC_MIME" "$MIME_DIR/packages/nfo_manager.xml"
    if command -v update-mime-database >/dev/null 2>&1; then
        update-mime-database "$MIME_DIR" >/dev/null 2>&1 || true
    fi
    echo "  MIME: text/x-nfo ($MIME_DIR/packages/nfo_manager.xml)"
fi
if command -v xdg-mime >/dev/null 2>&1; then
    echo "  .nfo: NFO Manager добавлен в список приложений (не по умолчанию)"
fi

# NFO Manager не должен становиться обработчиком .nfo по умолчанию:
# возвращаем прежнее приложение или первый другой рекомендованный вариант.
if command -v xdg-mime >/dev/null 2>&1 && command -v gio >/dev/null 2>&1; then
    if [ "$(xdg-mime query default text/x-nfo 2>/dev/null)" = "nfo_manager.desktop" ]; then
        if [ -n "$NFO_DEFAULT_BEFORE" ] &&
            [ "$NFO_DEFAULT_BEFORE" != "nfo_manager.desktop" ]; then
            xdg-mime default "$NFO_DEFAULT_BEFORE" text/x-nfo >/dev/null 2>&1 || true
        else
            nfo_apps="$(gio mime text/x-nfo 2>/dev/null || true)"
            for app in io.otsaloma.nfoview.desktop org.gnome.TextEditor.desktop \
                dev.zed.Zed.desktop geany.desktop gvim.desktop leafpad.desktop; do
                case "$nfo_apps" in
                    *"$app"*)
                        xdg-mime default "$app" text/x-nfo >/dev/null 2>&1 || true
                        break
                        ;;
                esac
            done
        fi
    fi
fi

# --- кэши -------------------------------------------------------------------
if command -v xdg-icon-resource >/dev/null 2>&1; then
    xdg-icon-resource forceupdate --theme hicolor >/dev/null 2>&1 || true
elif [ -f "$ICON_ROOT/index.theme" ] && command -v gtk-update-icon-cache >/dev/null 2>&1; then
    gtk-update-icon-cache -f -t "$ICON_ROOT" >/dev/null 2>&1 || true
fi
if command -v update-desktop-database >/dev/null 2>&1; then
    update-desktop-database "$APPS_DIR" >/dev/null 2>&1 || true
fi

# Не перехватываем открытие папок: если после установки NFO Manager стал
# обработчиком inode/directory по умолчанию, возвращаем файловый менеджер.
if command -v xdg-mime >/dev/null 2>&1 &&
    [ "$(xdg-mime query default inode/directory 2>/dev/null)" = "nfo_manager.desktop" ] &&
    command -v gio >/dev/null 2>&1; then
    dir_apps="$(gio mime inode/directory 2>/dev/null || true)"
    for fm in org.gnome.Nautilus.desktop org.kde.dolphin.desktop \
        dolphin.desktop thunar.desktop nemo.desktop pcmanfm.desktop; do
        case "$dir_apps" in
            *"$fm"*)
                xdg-mime default "$fm" inode/directory >/dev/null 2>&1 || true
                break
                ;;
        esac
    done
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
