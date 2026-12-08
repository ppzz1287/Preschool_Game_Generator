"""Turn implementation-stage asset recipes into local Blender and GLB files."""
import hashlib
import json
import os
from pathlib import Path
import shutil
import struct
import subprocess
import tempfile
from typing import Literal

from pydantic import Field, model_validator

from .schema import Strict

LAB = Path(__file__).resolve().parent
Vector = tuple[float, float, float]
MAX_GLB_BYTES = 8 * 1024 * 1024


class Part(Strict):
    name: str = Field(pattern=r'^[a-z][a-z0-9_]{0,39}$')
    shape: Literal['box', 'sphere', 'cylinder', 'cone', 'torus']
    position: Vector
    size: Vector
    rotation_deg: Vector
    color: str = Field(pattern=r'^#[0-9a-fA-F]{6}$')
    roughness: float = Field(ge=0, le=1)

    @model_validator(mode='after')
    def dimensions_are_bounded(self):
        if not all(0.001 <= value <= 100 for value in self.size):
            raise ValueError('Part sizes must be positive and bounded')
        if not all(abs(value) <= 360 for value in (*self.position, *self.rotation_deg)):
            raise ValueError('Part transforms must be bounded')
        return self


class Keyframe(Strict):
    frame: int = Field(ge=1, le=240)
    position_offset: Vector
    rotation_deg: Vector

    @model_validator(mode='after')
    def transforms_are_bounded(self):
        if not all(abs(value) <= 360 for value in (*self.position_offset, *self.rotation_deg)):
            raise ValueError('Keyframe transforms must be bounded')
        return self


class Clip(Strict):
    name: str = Field(min_length=1, max_length=80)
    target: str
    keys: list[Keyframe] = Field(min_length=2, max_length=16)


class Recipe(Strict):
    parts: list[Part] = Field(min_length=1, max_length=64)
    clips: list[Clip] = Field(max_length=12)

    @model_validator(mode='after')
    def references_are_valid(self):
        names = {part.name for part in self.parts}
        if len(names) != len(self.parts) or 'asset_root' in names:
            raise ValueError('Part names must be unique and cannot be asset_root')
        if len({clip.name for clip in self.clips}) != len(self.clips):
            raise ValueError('Clip names must be unique')
        for clip in self.clips:
            frames = [key.frame for key in clip.keys]
            if clip.target not in names | {'asset_root'} or frames != sorted(set(frames)):
                raise ValueError('Clips need an existing target and strictly increasing frames')
        return self


class AssetRecipes(Strict):
    recipes: dict[str, Recipe]


class BlenderUnavailable(Exception):
    pass


def find_blender():
    configured = os.environ.get('SHIJIE_BLENDER_EXE')
    if configured:
        candidate = Path(configured)
        if candidate.is_file():
            return str(candidate.resolve())
        raise BlenderUnavailable('SHIJIE_BLENDER_EXE does not point to a Blender executable')
    if executable := shutil.which('blender'):
        return executable
    if os.name == 'nt':
        import winreg

        registry = r'SOFTWARE\Microsoft\Windows\CurrentVersion\Uninstall'
        candidates = []
        for hive in (winreg.HKEY_LOCAL_MACHINE, winreg.HKEY_CURRENT_USER):
            try:
                with winreg.OpenKey(hive, registry) as entries:
                    for index in range(winreg.QueryInfoKey(entries)[0]):
                        with winreg.OpenKey(entries, winreg.EnumKey(entries, index)) as entry:
                            try:
                                name = winreg.QueryValueEx(entry, 'DisplayName')[0]
                                if name.casefold() == 'blender':
                                    directory = Path(winreg.QueryValueEx(entry, 'InstallLocation')[0])
                                    candidates.extend([directory / 'blender.exe', *directory.glob('Blender */blender.exe')])
                            except OSError:
                                continue
            except OSError:
                continue
        for candidate in sorted(candidates, reverse=True):
            if candidate.is_file():
                return str(candidate)
    raise BlenderUnavailable('Blender was not found on this machine')


def inspect_glb(path, required_clips):
    if path.stat().st_size > MAX_GLB_BYTES:
        raise ValueError('BLENDER_ASSET_TOO_LARGE')
    data = path.read_bytes()
    if len(data) < 20:
        raise ValueError('BLENDER_GLB_INVALID')
    magic, version, length, json_size, chunk_type = struct.unpack_from('<4sIIII', data)
    if magic != b'glTF' or version != 2 or length != len(data) or chunk_type != 0x4E4F534A or json_size > len(data) - 20:
        raise ValueError('BLENDER_GLB_INVALID')
    document = json.loads(data[20:20 + json_size])
    clips = [clip.get('name') for clip in document.get('animations', [])]
    if not document.get('meshes') or not set(required_clips) <= set(clips):
        raise ValueError('BLENDER_GLB_MESH_OR_CLIPS_MISSING')
    if any('uri' in resource for key in ('images', 'buffers') for resource in document.get(key, [])):
        raise ValueError('BLENDER_GLB_EXTERNAL_RESOURCE')
    return {'bytes': len(data), 'sha256': hashlib.sha256(data).hexdigest(), 'animation_clips': clips}


def build_asset(executable, run, request, recipe, *, y_up=False, textures=None):
    asset_id = request['scene_object_id']
    folder = Path(tempfile.mkdtemp(prefix=f'blender-{asset_id}-', dir=run))
    recipe_file = folder / 'recipe.json'
    recipe_file.write_text(recipe.model_dump_json(indent=2), encoding='utf-8')
    if textures:
        if not set(textures)<={p.name for p in recipe.parts}:raise ValueError('TEXTURE_PART_REFERENCE_INVALID')
        (folder/'textures').mkdir()
        mapping={}
        for name,source in textures.items():
            target=folder/'textures'/(name+'.png');shutil.copyfile(source,target);mapping[name]=target.relative_to(folder).as_posix()
        (folder/'textures.json').write_text(json.dumps(mapping),encoding='utf-8')
    result = subprocess.run(
        [executable, '--background', '--factory-startup', '--disable-autoexec',
         '--python-exit-code', '1', '--python', str(LAB / 'build_blender_asset.py'),
         '--', str(recipe_file.resolve()), *(['--y-up'] if y_up else [])],
        capture_output=True, text=True, encoding='utf-8', errors='replace', timeout=90,
    )
    (folder / 'blender.log').write_text(result.stdout + result.stderr, encoding='utf-8')
    glb, blend = folder / 'model.glb', folder / 'model.blend'
    if result.returncode or not (glb.is_file() and blend.is_file()):
        raise ValueError('BLENDER_ASSET_BUILD_FAILED')
    texture_report={}
    if textures:
        texture_report=inspect_texture_bindings(glb,textures)
    return {'id': asset_id, 'glb': glb.relative_to(run).as_posix(), 'texture_bindings':texture_report,
            'blend': blend.relative_to(run).as_posix(), **inspect_glb(glb, request['animation_clips'])}

def inspect_texture_bindings(path,expected):
    import io
    from PIL import Image
    data=path.read_bytes();size=struct.unpack_from('<I',data,12)[0];document=json.loads(data[20:20+size]);offset=20+size
    length,kind=struct.unpack_from('<II',data,offset)
    if kind!=0x004e4942:raise ValueError('TEXTURE_GLB_BIN_MISSING')
    binary=data[offset+8:offset+8+length];result={}
    for name,source in expected.items():
        nodes=[n for n in document['nodes'] if n.get('name')==name and 'mesh' in n]
        if len(nodes)!=1:raise ValueError('TEXTURE_NODE_BINDING_INVALID')
        primitives=document['meshes'][nodes[0]['mesh']]['primitives'];rows=[]
        for primitive in primitives:
            uv=primitive.get('attributes',{}).get('TEXCOORD_0')
            if uv is None or not document['accessors'][uv]['count']:raise ValueError('TEXTURE_UV_MISSING')
            material=document['materials'][primitive['material']]['pbrMetallicRoughness'];texture=material.get('baseColorTexture')
            if not texture or texture.get('texCoord',0)!=0:raise ValueError('BASE_COLOR_TEXTURE_MISSING')
            if material.get('baseColorFactor',[1,1,1,1])!=[1,1,1,1]:raise ValueError('TEXTURE_FACTOR_TINTED')
            image=document['images'][document['textures'][texture['index']]['source']]
            if 'bufferView' not in image or 'uri' in image:raise ValueError('TEXTURE_NOT_EMBEDDED')
            view=document['bufferViews'][image['bufferView']];start=view.get('byteOffset',0);raw=binary[start:start+view['byteLength']]
            original=Image.open(source).convert('RGBA');decoded=Image.open(io.BytesIO(raw)).convert('RGBA')
            if original.size!=decoded.size or original.tobytes()!=decoded.tobytes():raise ValueError('EMBEDDED_TEXTURE_PIXELS_CHANGED')
            rows.append({'source_sha256':hashlib.sha256(Path(source).read_bytes()).hexdigest(),'embedded_sha256':hashlib.sha256(raw).hexdigest(),'rgba_sha256':hashlib.sha256(decoded.tobytes()).hexdigest(),'size':list(decoded.size),'uv_accessor':uv,'uv_count':document['accessors'][uv]['count'],'base_color_factor':material.get('baseColorFactor',[1,1,1,1])})
        result[name]=rows
    return result
