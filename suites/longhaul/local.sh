# Source from the controller shell only. No credentials in this file.
export LONG_CLIENTS="${LONG_CLIENTS:-$HOME/TeoTaskBench}"
assets="${LONG_MATERIALS:-$HOME/.longhaul-tests/materials}"
export STOCK="$assets/stock" SKY_FREEHAND_PACKAGE="$assets/sky-0.1.0-beta.5.0.9-macos-arm64"
export TTBRIDGE="$assets/bridge" MRHOME="${MRHOME:-$HOME/omni-route-harness}"
export TTIMAGE=58145caec316fb5cec5f429064bb41a42a5e3984f19d048ab76c834949153076
export D="${D:-$HOME/.longhaul-tests}"
export TT_STAGE="${TT_STAGE:-$D/stage}" TT_TARGET="${TT_TARGET:-/var/home/core/sky-stage}"
umask 077
mkdir -p "$D/stage"
