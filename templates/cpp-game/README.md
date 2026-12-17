# C++ game template

1. Edit `manifest.json` — `id`, `title`, `version`, developer-chosen
   `maxPlayers` (1-50), and the `capabilities` your logic uses.
2. Build your world in `scene.json` (+ textures/models/audio beside it).
3. Write rules in `main.cpp` against `gv/sdk.hpp` (see SDK
   `docs/API_REFERENCE.md`). Logic sources are declared, never embedded
   in the package.
4. Package it:

   ```sh
   python3 <GameVerse-SDK>/tools/gvpack.py build . --out my-game.gvpkg
   python3 <GameVerse-SDK>/tools/gvpack.py verify my-game.gvpkg
   ```

5. Publish through Studio / the developer portal. Publishing is a
   platform step; this template only produces a verified package.
