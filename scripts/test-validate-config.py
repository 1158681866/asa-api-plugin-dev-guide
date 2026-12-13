"""Regression: the published guide example is the positive test fixture."""
from pathlib import Path
import importlib.util
import json
import sys

sys.dont_write_bytecode = True
skill = Path(__file__).resolve().parents[1] / 'skills' / 'asa-api-plugin-dev'
spec = importlib.util.spec_from_file_location('validate_config', skill/'scripts'/'validate_config.py')
validator = importlib.util.module_from_spec(spec)
spec.loader.exec_module(validator)
reference = (skill/'references'/'config-and-packaging.md').read_text('utf-8')
guide = reference.split('```jsonc\n', 1)[1].split('\n```', 1)[0]
config = '{"Enabled":false,"IntervalSeconds":60,"Groups":[{"Group":"Default","Limit":2}],"IgnoredIds":[]}'
meta = '{"FullName":"PluginName","Version":1.0}'
validator.check(config, guide, meta)
url = json.dumps('https://example.invalid/a//b?key="value"')
validator.check(config.replace('"Default"', url), guide.replace('"Default"', url), meta)
for label, runtime, doc, plugin in [
    ('field table', config, '{"配置项":{},"展示配置":'+config+'}', meta),
    ('duplicate display', config, guide.replace('"Enabled":', '"展示配置": {}, // 多余\n  "Enabled":'), meta),
    ('nested comment', config, guide.replace('// 普通玩家的权限组名。', ''), meta),
    ('heading', config, guide.replace('配置项说明', '字段'), meta),
    ('wrong order', '{"IntervalSeconds":60,"Enabled":false,"Groups":[{"Group":"Default","Limit":2}],"IgnoredIds":[]}', guide, meta),
    ('type', config.replace('false','0'), guide, meta),
    ('value', config.replace('60','30'), guide, meta),
    ('duplicate key', config, guide.replace('"Enabled":','"Enabled": false, // 重复\n  "Enabled":'), meta),
    ('strict runtime', config+' // not JSON', guide, meta),
    ('version', config, guide, meta.replace('1.0','2.0')),
    ('disabled unload', config, guide, meta.replace('{','{"PreventUnloading":true,')),
]:
    try:
        validator.check(runtime, doc, plugin)
    except ValueError:
        print('REJECTED', label)
    else:
        raise SystemExit('Unexpected pass: '+label)
print('CONFIG_TEST_PASS 2 positive, 11 negative')

# Validate the actual MySQL examples together, not just a synthetic schema.
db_doc = (skill/'references'/'database-and-integrations.md').read_text('utf-8')
db_json = db_doc.split('```json\n', 1)[1].split('\n```', 1)[0]
db_section = reference.split('### MySQL 行内注释示例', 1)[1].split('```jsonc\n', 1)[1].split('\n```', 1)[0]
db_guide = guide.split('  "Enabled":', 1)[0] + db_section + '\n}'
validator.check(db_json, db_guide, meta)
db = json.loads(db_json)
validator.check_packaged_passwords(db)
if db['Mysql']['MysqlSsl'] is not True or db['Mysql']['MysqlUser'] or db['Mysql']['MysqlDB']:
    raise SystemExit('Unexpected public MySQL defaults')
for section, key in [('Mysql', 'MysqlPass'), ('Database', 'Password'), ('MySQL', 'Password')]:
    try:
        validator.check_packaged_passwords({'Instances': [{section: {key: 'fixture-only'}}]})
    except ValueError as exc:
        if 'fixture-only' in str(exc):
            raise SystemExit('Unexpected sensitive value in error')
    else:
        raise SystemExit('Expected packaged password rejection')
print('MYSQL_TEMPLATE_PASS / 3 password checks')
