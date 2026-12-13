# 测试、编译与打包

## 本地可测内容

- 配置加载
- 配置默认值
- 字符串模式归一化
- 数值 clamp
- 状态管理
- 文本模板替换
- 资源路径转换

## 本地不可完全验证内容

- Hook 是否在服务器实际触发
- native field 是否游戏内生效
- 与其他插件是否冲突
- 长时间运行是否无响应

## MSBuild 示例

```powershell
& "<VS>\\MSBuild\\Current\\Bin\\amd64\\MSBuild.exe" ".\\plugin.sln" /p:Configuration=Release /p:Platform=x64
```

自动化脚本不要假设开发机一定安装 Visual Studio Community。使用 `vswhere.exe` 同时兼容 Community、Enterprise、Professional 和 Build Tools：

```powershell
$vswhere = "C:\\Program Files (x86)\\Microsoft Visual Studio\\Installer\\vswhere.exe"
$msbuild = & $vswhere -latest -products * -requires Microsoft.Component.MSBuild -find "MSBuild\\**\\Bin\\amd64\\MSBuild.exe" |
    Select-Object -First 1
& $msbuild ".\\plugin.sln" /p:Configuration=Release /p:Platform=x64
```

如果 `package.ps1` 含中文并由 Windows PowerShell 5.1 执行，保存为 UTF-8 BOM，并用 `powershell.exe -File .\\package.ps1` 做一次真实验证。无 BOM UTF-8 脚本可能在 `pwsh` 中正常，却在 Windows PowerShell 中出现中文乱码或字符串终止符解析错误。

切换 AsaApi SDK 分支后，如果头文件开始报 C++ 标准相关错误，例如 `std::string_view::starts_with` 不存在，或 `FindScriptStruct` 附近出现模板 `>>` 语法错误，先检查工程文件里的 `<LanguageStandard>`。较新的 AsaApi SDK 可能需要 C++20，把插件工程和测试工程从 `stdcpp17` 调整到 `stdcpp20` 后再重新编译。这个现象通常说明编译标准不够新，不等于某个业务 Hook 或字段已经失效。

官方 AsaApi 工程如果固定了本机没有的 `<VCToolsVersion>`，会在构建开始时报 `MSB8070`。先确认本机已安装的 MSVC 目录，再使用 `/p:VCToolsVersion=<已安装版本>` 覆盖本次构建，不要为了机器差异修改官方工程。SDK 源码更新后还要同步刷新 `out_lib\\AsaApi.lib`，不能只更新头文件。

插件依赖的 `json.hpp`、`fmt` 等头文件不要用多层相对路径转发到临时下载目录或另一个无关插件。优先使用当前 SDK 已公开的包含目录，或在项目内固定所需版本；构建前应验证这些路径在干净环境中真实存在。

### Release DLL 新鲜度与 PDB 路径

正式发布优先在打包前执行一次 `Release|x64` 的 `Rebuild`，成功后再复制本次构建输出的 DLL。若打包脚本复用已有 DLL 并只做时间新鲜度检查，输入不能只包含 `.cpp/.h`；至少还要包含 `.sln/.vcxproj` 以及实际参与本项目构建的自定义 `.props/.targets`。任一输入比 DLL 新时必须拒绝打包，避免编译标准、链接选项或依赖路径已经变化，却仍复制旧 DLL。

即使发布包不包含 `.pdb`，MSVC 生成的 DLL 仍可能在 PE CodeView/RSDS 记录中保存完整 PDB 路径。Release 链接应让该记录只保留文件名或其他非本机路径，例如使用 `/PDBALTPATH:%_PDB%`。打包后应对实际包内 DLL 执行 `dumpbin /headers` 检查 `Format: RSDS`，并扫描 ZIP staging 或解压内容中的已知用户目录、项目根目录和 SDK 根目录；出现盘符绝对路径、UNC 路径或本机路径片段时拒绝发布。

## 测试

如果有测试 exe：

```powershell
& ".\\build\\Release\\plugin_core_tests.exe"
```

### 本机 Web 配置器冒烟测试

测试“桌面 EXE 启动本机回环 Web 服务并打开浏览器”的配置器时，不要把随机临时目录解包、隐藏启动未签名 EXE、动态端口枚举、HTTP 请求、强制结束进程和递归清理全部堆进一个 PowerShell 脚本。即使全程只访问 `127.0.0.1`，这种加载器式行为组合也可能触发 `PS.NetLoader`、downloader 或类似启发式检测。

优先使用项目测试程序，或让配置器从标准输出、固定端口文件或明确 IPC 返回回环地址；使用可追踪的启动方式和正常关闭接口，只清理固定前缀且已验证边界的测试目录，并在 `finally` 中收尾。脚本语言不是安全边界，换成 Python 不能替代行为收敛。

发生毒报时按以下顺序取证：

1. 记录被检出的精确路径、哈希和时间。
2. 枚举最终 ZIP 条目，确认测试脚本是否真的进入发布包。
3. 分别核对包内 DLL/EXE 哈希，并检查是否存在外部下载、持久化、进程注入或凭据行为。
4. 将“开发测试脚本被拦截”和“发布物被检出”分开报告；不要直接把前者等同于发布包感染，也不要给整个项目目录添加杀毒排除项。

## 打包

推荐提供 `package.ps1`：

```powershell
& ".\\package.ps1" -Configuration Release
```

### 本地测试目录检查

`build/package/<Plugin>/` 是本地测试目录，不是发放级产物。打包后检查：

- 目录已刷新，DLL 时间和本地配置符合本次测试目标。
- `PluginInfo.json`、`config.json`、`config说明.json` 存在。
- `README.md`、`CHANGELOG.md` 副本可以保留；不得为了精简 ZIP 删除这些文件或源码树中的权威版本。
- 若目录保留真实本地配置，打包流程没有用公开模板或脱敏占位符覆盖它。

默认最终目录视图为：

```text
build/package/
  <Plugin>/
  <Plugin>-Release.zip
```

除非项目已有其他规范或用户明确指定，不另建长期 `release/` 目录，也不生成第二个“测试包”ZIP；本地测试目录本身就是测试包。

### 最终对外 ZIP 检查

- ZIP 已更新，且只包含 DLL、`PluginInfo.json`、`config.json`、`config说明.json` 和确属运行必需的额外文件；每个额外文件都能说明运行依赖原因。
- `README.md`、`CHANGELOG.md` 和纯开发示例未进入 ZIP。
- 除非用户明确指定其他格式，`config说明.json` 必须采用紧凑 JSONC 行内中文注释。保留“插件信息”和“配置项说明”两个注释标题；插件信息对象后直接写同包运行配置，保持键名、顺序、层级、数组、类型和值一致。禁止字段表和重复展示配置。核实版本、加载、卸载与重载方式；不支持的操作写明限制。
- 打包后必须对每个最终 ZIP 执行 `python scripts/validate_config.py <ZIP路径>`（相对 Skill 根目录）或等效校验。失败不得交付；用户明确指定其他格式时按对应格式另验。
- 对外 ZIP 使用脱敏模板。MySQL 主机用回环地址，账号、密码、库名留空；内部 ZIP 也不写真实密码。本地已填写的配置不能被覆盖。
- 白名单/黑名单、奖励、权限名单、Webhook 等会生效的示例数据只放在 `config说明.json` 的注释中，正式 `config.json` 保持空列表、关闭或无目标等安全默认值。

生成 ZIP 时优先使用临时 staging 或显式 ZIP 白名单；如果直接从本地测试目录压缩，可先生成 ZIP，再把 `README.md`、`CHANGELOG.md` 等副本放回测试目录。验证脚本应同时断言 ZIP 条目符合白名单，且本地测试目录及其配置未被精简流程破坏。

临时 staging 默认放在 `build/package/.<Plugin>-<Configuration>-zip-stage/` 这类点号开头的内部目录中。递归删除前先解析绝对路径并确认目标位于当前项目的 `build/package/` 内；创建、复制、压缩和校验放进 `try/finally`，保证成功、失败或校验异常后都清理。最终还要枚举 `build/package/`、查看 ZIP 条目，并确认 `build/` 下没有 `stage` / `staging` 残留或无脚本引用的一次性验证包、日志。

## 交付信息

- 编译结果
- 测试结果
- 包目录
- DLL 时间
- 服务器上要验证的日志或游戏内效果
