# API 查询

官方文档 / ASA API wiki 是第一查询入口和默认依据；资料足够时直接按文档实现并停止，不查 SDK、不先照抄成熟插件。本地头文件只用于解决官方未覆盖、写得不清楚、疑似过期，或已经出现签名/编译不一致的问题。

## 查询顺序

1. 先查官方文档 / ASA API wiki：`https://arkserverapi.wiki/asa/index.html`。
2. 如果官方资料已经足够支撑实现，直接按文档实现并停止查询；不要为了“保险”优先翻 SDK 字段或成熟插件源码。`文档优先` 高于 `SDK 里字段能编译`。
3. 对常见能力先在官方文档/wiki 中找 AsaApi / ArkApi 标准封装、`AsaApi::GetApiUtils()`、SDK helper 或对象公开安全函数；不要先写底层字段访问再回头找封装。
4. 官方没有、写得不清楚、疑似过期，或编译/签名对不上时，再从项目文件里找 SDK include / lib 路径。
5. 只有进入第 4 步后，才搜索本地 AsaApi SDK 头文件，确认当前编译版本的签名和字段。有 `rg` 时优先使用；没有时使用 `git grep`、PowerShell `Select-String` 或当前 Agent 提供的等价搜索能力。
6. 需要借鉴业务写法时，再看成熟插件源码。
7. 如果本地 SDK 和官方文档 / wiki 不一致，编译以本地 SDK 为准，并在交付说明里标出差异。

## SDK 更新判断

- 同时检查官方发布页/标签、目标稳定分支和本地 SDK commit；记录检查日期与差异。API 版本号和 Release 标签不变，稳定分支仍可能合入游戏版本适配或内联封装修正，不能据此断言“不需要更新”。
- 先看提交差分，再决定更新范围：仅游戏接口头文件或内联封装变化时，检查插件实际依赖的函数签名、符号 key、传值/指针/引用语义及间接调用；不要只按文件名判断影响。头文件修正通常需要重编译受影响插件，不等于服务器 `AsaApi.dll` 有新正式包。
- 已合入稳定分支的纯头文件修正，若确认 AsaApi 核心、公开接口、导出和虚表 ABI 均未变化，可继续使用来源可验证的对应正式版本 `AsaApi.lib`。来源不明时备份原库，改用官方发布包中的库或同源重建；哈希不同只说明文件不同，不能单独证明 ABI 不兼容。
- 核心实现、公开接口、导出或虚表 ABI 变化时，使用匹配的头文件、导入库和服务器运行库整体验证。未合并开发分支不直接替换生产基线，只做隔离前向检查，详见 [开发流程](development-workflow.md)。
- 更新后执行插件 Release 全量重建、已有测试与打包检查，服务器侧再验证加载和核心功能，并按是否允许热卸载选择重载或停服重启。`PluginInfo.MinApiVersion` 应覆盖实际依赖的 API 能力；不能只更新编译 SDK，仍声明一个缺少所需能力的旧最低版本。
- 交付时区分最低依赖版本和实际验证版本。导入表只能证明直接依赖，内联封装、虚表和运行时解析的调用还要核对对应版本契约；不能仅凭本机 SDK 版本或一次成功链接断言最低兼容版本。

### API 2.1 / UE 5.8 迁移

- 官方 2.1 要求插件使用新头文件重新编译。生成头已拆分，按插件实际使用的 include、Hook、字段和调用逐项核对；原 Hook key 仍存在只能证明入口未删除。
- 新头中的部分 `StaticClass()` / `GetPrivateStaticClass()` 改为调用 API 导出的 `AsaApi::ResolveClass`。业务源码即使没有改动，也可能产生新的 DLL 导入依赖；此时需使用官方 2.1 导入库，并将最低 API 提高到 2.1。可用导入/导出对照确认目标运行库具备插件实际引用的符号。
- 分清三种材料：头文件决定编译时声明和内联调用，导入库连接 API 的导出，游戏版本缓存供运行时解析游戏函数和字段位置。缓存暂未就绪不影响离线编译；缓存更新通常无需重编译，但无法修复参数 ABI 或对象布局变化，服务器验证必须等对应游戏版本的缓存有效后进行。
- 官方 API 工程使用的工具集与业务插件工具集分别核对；采用官方预编译导入库时，不因 API 工程工具集升级就自动安装 IDE 或改掉插件的现有工具集。先验证当前 MSVC 能否编译新头、链接官方库，再按实际诊断处理依赖。

来源：[官方 2.1 公告](https://ark-server-api.com/resources/asa-server-api.31/updates#resource-update-1276)、[2.1 发布包](https://github.com/ArkServerApi/AsaApi/releases/tag/2.1)。

### API 2.11 跟进

- 官方 2.11 修正 UE 5.8 对象表结构布局，并调整 `TSoftClassPtr` 的字符串构造和 `HasOffset` 的声明。直接读取 `FUObjectArray`、`FUObjectItem`、对象表布局，或直接依赖受影响 `TSoftClassPtr` 构造行为的插件，应使用 2.11 头文件重新编译并重新验证。
- 只通过 `TWeakObjectPtr`、`GetWeakReference`、`StaticClass()` / `GetPrivateStaticClass()`、公开 API helper 使用对象的插件，不应仅凭版本更新强制重编译；先检查实际 include、内联调用和 DLL 导入，再执行 Release 构建或最小运行验证。
- 2.11 的对象表修正属于 API/运行时兼容更新，和服务端缓存是两件事：缓存负责当前游戏版本的函数/字段位置，头文件和 API 运行库负责调用契约与对象解析。两者都匹配目标服务器后才算完成上服验证。

来源：[官方 2.11 发布提交](https://github.com/ArkServerApi/AsaApi/commit/475e0f2)、[2.11 发布页](https://github.com/ArkServerApi/AsaApi/releases/tag/2.11)。

## AsaApi 标准优先

默认优先级：

1. ASA API 官方文档 / Wiki 中明确记录的 API、签名和推荐写法。
2. 文档/wiki 指向或能确认的 AsaApi / ArkApi 标准工具封装、`AsaApi::GetApiUtils()`、SDK helper、插件框架安全函数。
3. 游戏对象公开的原生安全函数，例如 `GetPlayerViewPoint()`、`GetLocation()` 这类明确函数。
4. 已有成熟插件验证过、且当前 SDK 签名一致的写法。
5. 底层字段、组件字段、私有类信息、`NativeCall`、手写偏移。

第 5 类不能作为首选。常见底层访问包括但不限于：

- `xxxField()` / `TargetingTeamField()` / `OwningPlayerIDField()` 等字段访问器。
- `ClassPrivateField()`、`RootComponentField()`、`PawnField()`。
- `GetNativePointerField(...)`。
- 直接读写 `BitFieldValue`。
- 直接读取组件 `RelativeLocation`、`RelativeRotation`、`RelativeScale3D`。
- 直接调用未确认语义的 `NativeCall(...)`。
- 直接拿 CDO / ClassDefaultObject / Outer 链做业务判断。

必须使用第 5 类时，要求：

- 先说明已查过没有可用 AsaApi/ArkApi 标准封装或公开安全函数。
- 把访问集中封装到小函数，不把字段访问散落在业务流程里。
- 做空指针、类型检查、异常保护和低噪声日志。
- 在代码注释标明“未找到更高层封装 / 待上服验证”。
- 写字段、Destroy Actor、Spawn 后归属设置这类高风险路径必须有配置开关、权限限制、回滚或测试服验证步骤。
- 交付说明里区分“已编译确认”和“仍需上服确认”。

## 常用搜索

使用任一能递归搜索源码并显示文件与行号的工具即可。例如：

```powershell
rg -n "DECLARE_HOOK|SetHook|FunctionName" <sdk-or-project>
git grep -n -E "DECLARE_HOOK|SetHook|FunctionName" -- <path>
Get-ChildItem <sdk-or-project> -Recurse -File | Select-String "DECLARE_HOOK|SetHook|FunctionName"
```

同样的方法可用于搜索消息接口、字段访问器和 UTF-8 转换函数；不要因为某个 Agent 没有 `rg` 就跳过符号核对。

## 字符串编码

处理玩家输入、中文配置、玩家名、聊天消息、RCON 回复时，先确认 `FString` 与 `std::string` 的编码转换方式。

- 需要保留中文或其他非 ASCII 字符时，优先使用 SDK 中的 UTF-8 转换，例如 `FString::ToStringUTF8()`、`FString::FromStringUTF8()` 或 `TCHAR_TO_UTF8`。
- `FString::ToString()` 在部分 SDK 封装中可能走 ANSI 转换，适合纯英文标识，不适合玩家输入、中文别名、中文显示名。
- 如果命令支持中文参数，要给 core tests 或手动测试覆盖中文别名、中文玩家名、中文配置读取。
- 日志输出、游戏内聊天、配置解析可能分别需要不同编码处理；不要用“能编译”代替“游戏内显示正确”。
- AsaApi 控制台日志不一定走 `FString` 链路；中文日志乱码时按 `debugging.md` 的 `Log::GetLog()` / 系统 ACP 方案处理，不要把日志修法套到游戏内聊天或 HTTP/JSON 数据上。

## Hook 规则

- 声明 Hook 前优先用官方文档 / wiki 确认原生函数名和参数类型；官方没有时再查本地 SDK，并记录来源。
- 如果 Hook 能直接提供目标 actor / object，通常先评估是否满足需求。
- 全局脚本派发、高频事件路径这类宽泛 Hook 需要说明业务必要性、触发频率和验证方式。
- 插件加载时如果在 `Offsets::GetAddress` / `SetHookInternal` 崩溃，通常是 Hook 签名或 SDK/服务器版本不匹配。

## 字段封装

- 本地 SDK 里的 bitfield 往往返回 `BitFieldValue<bool, ...>`，不是普通 `bool`。不要直接写 `!obj->SomeFlag()` 这种表达式，编译可能报“无法应用于 BitFieldValue”。
- 需要读这类字段时，先查当前 SDK 的封装用法或同项目已有写法；如果能用更明确的对象关系替代，例如在线玩家列表、控制器指针、类名或已确认字段，优先用这些更直接的判断。
- 不要把“字段能编译”当作“运行时安全”。尤其是蓝图路径、玩家位置/朝向、RootComponent transform、ClassPrivateField、容器/休眠结构组件、Spawn 后归属设置，优先找 AsaApi 标准 helper；没有 helper 时再隔离字段访问并上服验证。

## Wiki 用法

wiki 适合发现函数和查签名，是默认第一入口；只要 wiki 信息足够，就不为了“保险”再查本地 SDK。只有编译失败、签名不一致或 wiki 缺资料时再对照本地头文件。
