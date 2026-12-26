import json
s=json.load(open('scene.gltf'));assert s['asset']['version']=='2.0' and s['meshes'] and s['nodes'] and s['buffers']
