"""Check one plugin folder or final ZIP, without extracting or printing its configuration."""
import json
import math
from pathlib import Path
import re
import sys
import zipfile

FILES = ('config.json', 'config说明.json', 'PluginInfo.json')
TOKEN = re.compile(r'"(?:[^"\\]|\\.)*"|//.*')
TITLE = re.compile(r'\s*//[\s=\-─]*(插件信息|配置项说明)[\s=\-─]*')


def require(ok, message):
    if not ok:
        raise ValueError(message)


def unique(pairs):
    result = dict(pairs)
    require(len(result) == len(pairs), '重复键')
    return result


def finite(token):
    value = float(token)
    require(math.isfinite(value), '非有限数值')
    return value


def parse(text):
    obj = json.loads(text, object_pairs_hook=unique, parse_float=finite, parse_constant=finite)
    require(isinstance(obj, dict), '根节点必须为对象')
    return obj


def check(config, guide, metadata):
    runtime, meta = parse(config), parse(metadata)
    lines, titles, keys = [], [], []
    for number, line in enumerate(guide.splitlines(), 1):
        title = TITLE.fullmatch(line)
        if title:
            titles.append((title[1], number))
        comment, fields = '', []
        for token in TOKEN.finditer(line):
            if token[0].startswith('//'):
                comment = token[0][2:]
                line = line[:token.start()]
                break
            if line[token.end():].lstrip().startswith(':'):
                fields.append(json.loads(token[0]))
        if fields:
            keys.append((fields[0], number))
            if len(titles) == 2:
                require(len(fields) == 1, f'第 {number} 行需要逐行说明字段')
                if not line.rstrip().endswith('{'):
                    require(re.search(r'[\u3400-\u9fff]', comment), f'第 {number} 行缺行内中文说明')
        lines.append(line)
    require([t[0] for t in titles] == ['插件信息', '配置项说明'], '缺少或重复分隔标题')
    doc = parse('\n'.join(lines))
    require(next(iter(doc), None) == '插件信息', '首项必须是插件信息')
    info = doc.pop('插件信息')
    require(isinstance(info, dict), '插件信息必须是对象')
    require(keys and titles[0][1] < keys[0][1] < titles[1][1], '插件信息标题位置不正确')
    header = '\n'.join(lines[:titles[1][1]-1]).rstrip().removesuffix(',')
    require(list(parse(header+'}')) == ['插件信息'], '配置项说明分隔标题必须位于两个区段之间')
    for field in ('名称', '内部标识', '作者', '运行配置', '插件加载命令', '插件卸载命令', '配置重载命令'):
        require(isinstance(info.get(field), str) and info[field].strip(), f'插件信息不完整：{field}')
    require(info['内部标识'] == meta.get('FullName'), '插件标识不一致')
    require(type(meta.get('Version')) in (int, float) and type(info.get('版本')) in (int, float)
            and info['版本'] == meta['Version'], '插件版本不一致')
    require(info['运行配置'].replace('\\', '/').split('/')[-1] == FILES[0], '运行配置文件名不正确')
    if meta.get('PreventUnloading') is True:
        require('plugins.unload' not in info['插件卸载命令'].lower(), '禁止热卸载时不能提供卸载指令')
    # Ordered serialization also distinguishes true from 1, including in arrays.
    require(json.dumps(doc) == json.dumps(runtime), '只允许一份配置树，键、顺序、类型和值必须与同包运行配置一致')


def check_packaged_passwords(value, database=False):
    """Only check distributable archives. Never log configuration values."""
    if isinstance(value, list):
        for item in value:
            check_packaged_passwords(item, database)
    elif isinstance(value, dict):
        for key, child in value.items():
            name = key.casefold()
            if name in ('mysqlpass', 'mysqlpassword') or (database and name in ('password', 'pass')):
                require(child == '', 'ZIP 中的数据库密码字段必须留空')
            check_packaged_passwords(child, database or name in ('database', 'mysql'))


def validate(path):
    if path.is_dir():
        raw = [(path / name).read_bytes() for name in FILES]
    else:
        with zipfile.ZipFile(path) as archive:
            members = {}
            for item in archive.infolist():
                name = item.filename.replace('\\', '/')
                if name.split('/')[-1] in FILES:
                    require(name not in members, 'ZIP 中配置文件重复')
                    members[name] = item
            require(len(members) == 3, '每个包应有且仅有一组配置文件')
            parents = {key.rpartition('/')[0] for key in members}
            require(len(parents) == 1, '配置文件不在同一目录')
            raw = [archive.read(next(v for k, v in members.items() if k.split('/')[-1] == f)) for f in FILES]
    config, guide, metadata = (data.decode('utf-8-sig') for data in raw)
    check(config, guide, metadata)
    if not path.is_dir():
        check_packaged_passwords(parse(config))


if __name__ == '__main__':
    if len(sys.argv) != 2:
        sys.exit('Usage: python validate_config.py <plugin-folder-or-zip>')
    try:
        validate(Path(sys.argv[1]))
    except (ValueError, OSError, zipfile.BadZipFile) as exc:
        sys.exit(f'CONFIG_FAIL: {exc}')
    print('CONFIG_JSONC_PASS')
