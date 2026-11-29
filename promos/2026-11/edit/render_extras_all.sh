#!/bin/zsh
# Queue: hero stills (full res) + all b-roll clips, then finish stills and encode b-roll.
cd "${0:A:h}/.."
B=/Applications/Blender.app/Contents/MacOS/Blender
rm -rf out/hero/raw && mkdir -p out/hero/raw
$B -b blender/promo.blend --python blender/render_extras.py -- hero > renders/extras_hero.log 2>&1
for job in "B1 916" "B1 169" "B2 916" "B3 916" "B4 916" "B5 916" "B5 169" "B6 916" "B6 169"; do
  set -- ${=job}
  rm -rf out/broll/frames/$1_$2
  $B -b blender/promo.blend --python blender/render_extras.py -- broll $1 $2 > renders/extras_$1_$2.log 2>&1
  echo "rendered $1 $2: $(ls out/broll/frames/$1_$2 | wc -l) frames"
done
.venv/bin/python -I edit/finish_stills.py
.venv/bin/python -I edit/encode_broll.py
