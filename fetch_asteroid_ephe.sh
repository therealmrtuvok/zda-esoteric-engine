#!/usr/bin/env bash
# Fetch Swiss Ephemeris data files for the named asteroids.
#
# Swiss Ephemeris keeps each numbered asteroid in its own file rather than in
# the main planet file. The ephemeris bundled with pyswisseph/kerykeion only
# carries the big four (Ceres, Pallas, Juno, Vesta) plus a few outer dwarf
# planets, so anything else needs its file downloaded once.
#
# Files are NOT committed: this repo is public and the data is Astrodienst's,
# not ours. ephe_ast/ is gitignored. Run this after a fresh clone.
#
# Directory layout is by thousands: asteroid 433 lives in ast0/, 1181 in ast1/.
# Astrodienst retired their own FTP; ephe.scryr.io is the mirror their
# ephemeris page now links to.
set -euo pipefail

MIRROR="https://ephe.scryr.io/ephe"
DEST="$(cd "$(dirname "$0")" && pwd)/ephe_ast"

# number:name  (name is a comment only; the file is named by number)
ASTEROIDS="
16:psyche
80:sappho
433:eros
447:valentine
1181:lilith
1221:amor
1388:aphrodite
"

for entry in $ASTEROIDS; do
    num="${entry%%:*}"
    name="${entry##*:}"
    padded="$(printf '%05d' "$num")"
    bucket="ast$((num / 1000))"
    file="se${padded}s.se1"
    mkdir -p "$DEST/$bucket"
    target="$DEST/$bucket/$file"

    if [ -s "$target" ]; then
        printf '  %-12s %s already present\n' "$name" "$file"
        continue
    fi

    code=$(curl -fsS -o "$target" -w '%{http_code}' --max-time 90 \
           "$MIRROR/$bucket/$file" || echo failed)
    if [ "$code" = "200" ] && [ -s "$target" ]; then
        printf '  %-12s %s  %s bytes\n' "$name" "$file" "$(wc -c < "$target" | tr -d ' ')"
    else
        rm -f "$target"
        printf '  %-12s %s FAILED (%s)\n' "$name" "$file" "$code" >&2
    fi
done

echo
echo "Done. Point Swiss Ephemeris at both paths, e.g.:"
echo "  EPHE_PATH=\"<bundled-ephe>:$DEST\""
