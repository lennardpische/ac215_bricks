#!/bin/bash
# For each studio catalogue building: summary (cached build, free), model.json, two renders.
set -u
API="${API:?set API to the app URL, from pulumi stack output url}"
R=$HOME/code/ac215_bricks/src/compiler/js/render_png.js
for key in arc burj cctv citic esb giza hallgrimskirkja harvard-hall memorial-hall patneff petronas shanghai taipei washington willis; do
  curl -s -X POST $API/api/v1/predict -H 'Content-Type: application/json' -d "{\"engine\":\"studio\",\"building\":\"$key\"}" > $key.summary.json
  m=$(python3 -c "import json;print(json.load(open('$key.summary.json'))['files']['model'])")
  curl -s -o $key.model.json "$API$m"
  node $R $key.model.json $key-card.png --view 3/4 --size 720x720 >/dev/null
  node $R $key.model.json $key-front.png --view 0.5,0.12 --size 960x720 >/dev/null
  echo "$key $(python3 -c "import json;d=json.load(open('$key.summary.json'));print(d.get('pieces'), d['validation']['score'])")"
done
