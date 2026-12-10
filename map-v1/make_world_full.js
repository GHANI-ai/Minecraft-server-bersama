// usage: wpscript make_world.js <inputDir> <outDir> <worldName>
var inDir = argv[1], outDir = argv[2], name = argv[3];
function log(s) { print(s); }
function layerByName(n) {
    try { return wp.getLayer().withName(n).go(); } catch (e) { log("layer '" + n + "' not found: " + e); return null; }
}

var hm = wp.getHeightMap().fromFile(inDir + '/height16.png').go();
var mf = wp.getMapFormat().withId('org.pepsoft.anvil.1.20.5').go();
var world = wp.createWorld().fromHeightMap(hm)
    .fromLevels(0, 65535).toLevels(0, 255)
    .withWaterLevel(62).withMapFormat(mf)
    .withLowerBuildLimit(-64).withUpperBuildLimit(320).go();
log("world created");

// terrain types from the terrain map (value = WorldPainter terrain index)
var tmap = wp.getHeightMap().fromFile(inDir + '/terrain.png').go();
var tb = wp.applyHeightMap(tmap).toWorld(world).applyToTerrain();
var tvals = [0, 3, 4, 5, 6, 7, 9, 28, 29, 34, 35, 36, 40, 44, 75];
for (var i = 0; i < tvals.length; i++) { tb = tb.fromLevel(tvals[i]).toTerrain(tvals[i]); }
tb.go();
log("terrain applied");

// biomes
var bl = layerByName('Biomes');
if (bl == null) { bl = layerByName('Biome'); }
var bmap = wp.getHeightMap().fromFile(inDir + '/biome.png').go();
var bvals = [0, 1, 2, 3, 4, 5, 6, 7, 10, 12, 14, 16, 21, 24, 27, 29, 30, 35, 37, 38, 44, 48, 50, 129, 131, 132, 140, 168, 245, 246, 247, 249, 250, 251, 252, 253, 254];
var bb = wp.applyHeightMap(bmap).toWorld(world).applyToLayer(bl);
for (var j = 0; j < bvals.length; j++) { bb = bb.fromLevel(bvals[j]).toLevel(bvals[j]); }
bb.go();
log("biomes applied");


// underground: WorldPainter caves/caverns/chasms with openings to the surface, plus default ores.
var Caves = Java.type('org.pepsoft.worldpainter.layers.exporters.CavesExporter$CavesSettings');
var Caverns = Java.type('org.pepsoft.worldpainter.layers.exporters.CavernsExporter$CavernsSettings');
var dim = world.getDimension(0);
function lyr(n) { try { return wp.getLayer().withName(n).go(); } catch (e) { print("layer " + n + " missing"); return null; } }
var caves = lyr('Caves'), caverns = lyr('Caverns'), chasms = lyr('Chasms'), res = lyr('Resources');
var landOnly = wp.createFilter().onlyOnLand().go();
var hiLand = wp.createFilter().onlyOnLand().aboveLevel(80).go();
if (caves) {
    var cs = new Caves(); cs.setSurfaceBreaking(true); cs.setLeaveWater(false);
    dim.setLayerSettings(caves, cs);
    wp.applyLayer(caves).toWorld(world).toLevel(7).withFilter(landOnly).go();
}
if (caverns) {
    var vs = new Caverns(); vs.setSurfaceBreaking(false);
    dim.setLayerSettings(caverns, vs);
    wp.applyLayer(caverns).toWorld(world).toLevel(4).withFilter(landOnly).go();
}
if (chasms) {
    try {
        var Chasms = Java.type('org.pepsoft.worldpainter.layers.exporters.ChasmsExporter$ChasmsSettings');
        var hs = new Chasms(); try { hs.setSurfaceBreaking(true); } catch (e) { print("chasm surfaceBreaking n/a"); }
        dim.setLayerSettings(chasms, hs);
    } catch (e) { print("chasm settings: " + e); }
    wp.applyLayer(chasms).toWorld(world).toLevel(3).withFilter(hiLand).go();
}
if (res) wp.applyLayer(res).toWorld(world).toLevel(8).go();
print("underground layers applied");
wp.saveWorld(world).toFile(outDir + '/' + name + '.world').go();
wp.exportWorld(world).toDirectory(outDir).go();
log("exported");
