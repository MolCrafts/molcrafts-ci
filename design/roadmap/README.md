# Roadmap widget design

A flower of dots: one petal per roadmap chapter, one dot per capability, the most finished nearest the centre. The sample shows Atomiverse.

```bash
python3 data.py ../../../Atomiverse/docs/roadmap   # chapters with CPU and CUDA columns -> data.json
node gen.mjs                                       # data.json -> svg/ and canvas/
```

- `svg/map-*.svg`, `svg/readme-*.svg`, `svg/strip-*.svg` are plain shapes and text. Drag them into Figma to edit them.
- `canvas/` holds the interactive page and the docs widget as design artboards.
- `README-example.md` is the README part: the card, then one native `<details>` per chapter with the names as `<kbd>`. GitHub keeps all of it (checked with its markdown API) and switches the images with the color theme.
