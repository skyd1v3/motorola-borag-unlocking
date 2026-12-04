#!/usr/bin/env bash
set -euo pipefail

# Perfil modular y reversible de desinflado / de-Google / de-Moto para
# Motorola Moto E22 (borag / Android 12 SOVS32.121-56-47) por ADB sin root.
#
# Uso:
#   ./scripts/borag-minimal-profile.sh --dry-run --minimal
#   ./scripts/borag-minimal-profile.sh --apply --minimal       # Tiers 1+2+3 (Bloat + Moto + De-Google + AOSP Keyboard)
#   ./scripts/borag-minimal-profile.sh --apply --offgrid       # Tiers 1+2+3+4 (agrega telefonía/carrier/print)
#   ./scripts/borag-minimal-profile.sh --restore <pkg|all>     # Restaura paquete(s) para user 0

AOSP_IME="com.android.inputmethod.latin/.LatinIME"

# Paquetes protegidos que NUNCA se eliminan (núcleo Android 12 + único launcher + cámara + Files + WebView)
PROTECTED=(
  android
  com.android.systemui
  com.android.settings
  com.android.shell
  com.android.keychain
  com.android.inputdevices
  com.android.externalstorage
  com.android.providers.settings
  com.android.providers.downloads
  com.android.providers.media
  com.android.providers.media.module
  com.android.bluetooth
  com.android.phone
  com.motorola.launcher3
  com.motorola.android.providers.settings
  com.ontim.camera2
  com.android.inputmethod.latin
  com.google.android.webview
  com.google.android.documentsui
  com.google.android.packageinstaller
  com.google.android.permissioncontroller
  com.google.android.ext.services
  com.google.android.ext.shared
  com.google.android.modulemetadata
  com.google.android.networkstack
  com.google.android.networkstack.permissionconfig
  com.google.android.networkstack.tethering
  com.google.android.connectivity.resources
  com.google.android.wifi.resources
  com.google.android.deskclock
  com.google.android.calculator
)

# Tier 1: Bloatware social, stubs, telemetría y servicios Motorola/Lenovo/Ontim out-of-support
TIER1=(
  com.facebook.katana
  com.facebook.appmanager
  com.facebook.system
  com.facebook.services
  com.aura.oobe.motorola
  com.motorola.brapps
  android.autoinstalls.config.motorola.layout
  com.motorola.ccc.ota
  com.motorola.ccc.devicemanagement
  com.motorola.ccc.mainplm
  com.motorola.ccc.notification
  com.motorola.motocare
  com.motorola.bach.modemstats
  com.motorola.help
  com.motorola.genie
  com.motorola.demo
  com.motorola.paks
  com.motorola.livewallpaper3
  com.motorola.timeweatherwidget
  com.motorola.timezonedata
  com.lenovo.lsf.user
  com.ontim.faceunlockservice
  com.ontim.powertouch
  com.ontim.fmradio
  com.android.partnerbrowsercustomizations.tmobile
  com.mediatek.omacp
  com.google.mainline.telemetry
  com.android.egg
  com.android.dreams.basic
)

# Tier 2: Aplicaciones consumidoras de Google
TIER2=(
  com.android.chrome
  com.google.android.youtube
  com.google.android.apps.youtube.music
  com.google.android.gm
  com.google.android.apps.maps
  com.google.android.apps.photos
  com.google.android.apps.docs
  com.google.android.apps.tachyon
  com.google.android.videos
  com.google.android.apps.googleassistant
  com.google.android.googlequicksearchbox
  com.google.android.apps.wellbeing
  com.google.android.apps.turbo
  com.google.android.apps.nbu.files
  com.google.android.marvin.talkback
  com.google.android.tts
  com.google.android.projection.gearhead
  com.google.android.calendar
  com.google.android.apps.wallpaper
  com.google.android.printservice.recommendation
)

# Tier 3: De-Google profundo (GMS, Play Store, GSF, SetupWizard y Gboard -> AOSP Keyboard)
TIER3=(
  com.google.android.gms
  com.android.vending
  com.google.android.gsf
  com.google.android.gms.location.history
  com.google.android.gmsintegration
  com.google.android.feedback
  com.google.android.configupdater
  com.google.android.onetimeinitializer
  com.google.android.partnersetup
  com.google.android.setupwizard
  com.google.android.apps.restore
  com.google.android.syncadapters.contacts
  com.google.android.inputmethod.latin
)

# Tier 4 (opcional para modo llavero off-grid puro): telefonía/carriers/impresión
TIER4=(
  com.google.android.dialer
  com.google.android.apps.messaging
  com.google.android.contacts
  com.google.android.ims
  com.google.android.carrier
  com.google.android.apps.carrier.carrierwifi
  com.android.imsserviceentitlement
  com.android.stk
  com.android.simappdialog
  com.android.bips
  com.android.printspooler
  com.google.android.captiveportallogin
)

MODE=""
USE_T1=0
USE_T2=0
USE_T3=0
USE_T4=0
RESTORE_TARGET=""

while [[ $# -gt 0 ]]; do
  case "$1" in
    --dry-run) MODE="dry-run" ;;
    --apply)   MODE="apply" ;;
    --tier1)   USE_T1=1 ;;
    --tier2)   USE_T2=1 ;;
    --tier3)   USE_T3=1 ;;
    --tier4)   USE_T4=1 ;;
    --minimal) USE_T1=1; USE_T2=1; USE_T3=1 ;;
    --offgrid) USE_T1=1; USE_T2=1; USE_T3=1; USE_T4=1 ;;
    --restore) MODE="restore"; RESTORE_TARGET="${2:-all}"; shift ;;
    -h|--help)
      sed -n '3,12p' "$0"
      exit 0
      ;;
    *) echo "Opción desconocida: $1"; exit 1 ;;
  esac
  shift
done

if [[ -z "$MODE" ]]; then
  echo "Especificá --dry-run, --apply o --restore <pkg|all>."
  exit 1
fi

adb get-state >/dev/null 2>&1 || { echo "ERROR: Sin dispositivo ADB."; exit 1; }

is_protected() {
  local pkg="$1"
  for p in "${PROTECTED[@]}"; do
    [[ "$pkg" == "$p" ]] && return 0
  done
  return 1
}

if [[ "$MODE" == "restore" ]]; then
  if [[ "$RESTORE_TARGET" == "all" ]]; then
    for pkg in "${TIER1[@]}" "${TIER2[@]}" "${TIER3[@]}" "${TIER4[@]}"; do
      adb shell cmd package install-existing --user 0 "$pkg" 2>&1 || true
    done
  else
    adb shell cmd package install-existing --user 0 "$RESTORE_TARGET"
  fi
  exit 0
fi

TARGETS=()
(( USE_T1 )) && TARGETS+=("${TIER1[@]}")
(( USE_T2 )) && TARGETS+=("${TIER2[@]}")
(( USE_T3 )) && TARGETS+=("${TIER3[@]}")
(( USE_T4 )) && TARGETS+=("${TIER4[@]}")

if [[ ${#TARGETS[@]} -eq 0 ]]; then
  echo "No se seleccionó ningún tier (--tier1/--tier2/--tier3/--tier4/--minimal/--offgrid)."
  exit 1
fi

# Guardia de seguridad para Tier 3 (Gboard): verificar AOSP Keyboard antes de tocar Gboard
if (( USE_T3 )); then
  if ! adb shell ime list -a | grep -q "mId=${AOSP_IME}"; then
    echo "ERROR: ${AOSP_IME} NO está instalado. Instalá primero AOSP Keyboard antes de quitar Gboard."
    exit 1
  fi
  if [[ "$MODE" == "apply" ]]; then
    echo "[*] Activando y fijando AOSP Keyboard puro (${AOSP_IME}) como teclado por defecto..."
    adb shell ime enable "$AOSP_IME"
    adb shell ime set "$AOSP_IME"
    adb shell settings put secure default_input_method "$AOSP_IME"
  else
    echo "[DRY-RUN] Activaría ${AOSP_IME} antes de quitar Gboard."
  fi
fi

INSTALLED="$(adb shell pm list packages | sed 's/^package://;s/\r//g')"
removed=0
skipped=0

for pkg in "${TARGETS[@]}"; do
  if is_protected "$pkg"; then
    echo "[PROTECTED] Saltando $pkg"
    continue
  fi
  if ! grep -qx "$pkg" <<< "$INSTALLED"; then
    skipped=$((skipped + 1))
    continue
  fi
  if [[ "$MODE" == "dry-run" ]]; then
    echo "[DRY-RUN] pm uninstall --user 0 $pkg"
    removed=$((removed + 1))
  else
    out="$(adb shell pm uninstall --user 0 "$pkg" 2>&1 | tr -d '\r')"
    if [[ "$out" == *"Success"* ]]; then
      echo "[OK] $pkg"
      removed=$((removed + 1))
    else
      echo "[FALLBACK disable] $pkg ($out)"
      adb shell pm disable-user --user 0 "$pkg" 2>&1 | tr -d '\r' || true
      removed=$((removed + 1))
    fi
  fi
done

echo ""
echo "Resumen ($MODE): $removed paquetes procesados, $skipped ya ausentes."
if [[ "$MODE" == "apply" ]]; then
  adb shell am force-stop com.android.settings 2>/dev/null || true
  echo "Paquetes activos restantes: $(adb shell pm list packages | wc -l)"
  echo "Teclado activo: $(adb shell settings get secure default_input_method)"
  echo "IMEs habilitados:"
  adb shell ime list -s
fi
