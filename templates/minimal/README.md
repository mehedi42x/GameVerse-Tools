# Minimal template

Scene-only package: `manifest.json` + `scene.json`, no developer logic.
Add assets (png/jpg/webp, glb/gltf, mp3/ogg/wav, json/txt/md) beside the
scene, declare `maxPlayers` (1-50, developer-chosen) and any
`capabilities`, then:

```sh
python3 <GameVerse-SDK>/tools/gvpack.py build . --out my-game.gvpkg
python3 <GameVerse-SDK>/tools/gvpack.py verify my-game.gvpkg
```
