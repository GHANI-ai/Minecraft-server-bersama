# Map v1 pipeline (Java world, played from Bedrock via Geyser)

1. `classify.py` + `build_terrain.py`: sketch -> heightmap, biome map, terrain map (5000x4500).
2. `make_world_full.js` (run with WorldPainter `wpscript`): builds the Java world (terrain, biomes, caves, ores).
3. `patch_status_par.py`: marks chunks `minecraft:surface` so the Minecraft server itself runs trees, ores, snow, geodes on load.
4. `drive.py` + `sites.json`: runs the official server and places real structures with `/place`
   (`minecraft:monument`, `minecraft:stronghold`, `shipwreck/*` templates).
5. `verify_sites.py`: counts structure blocks in the saved world.

The world files themselves (~0.5 GB) are not stored in git.
