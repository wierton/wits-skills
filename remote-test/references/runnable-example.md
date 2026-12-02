# 完整样例：Windows 发起 Linux 对照测试

本例验证上传、远程执行、正确性检查、超时终止和精简日志回传。远程只需要 Bash 和 Python 3 标准库，不修改 SDK，不安装软件。

测试对象为整数求和：baseline 使用 `sum(range(n))`，candidate 使用等差数列公式。两者都校验结果为 `4999950000`，运行 10 次、舍弃前 2 次，汇总后 8 次的计算耗时。这里的纳秒值只用于演示指标传递，不能作为硬件或通信性能结论。

## 文件

复制 [assets/example](../assets/example) 中的三个文件到同一个 Windows 目录：

```text
remote-test-example/
├── config.json
├── run.ps1
└── remote.py
```

- [config.json](../assets/example/config.json)：机器账号、路径、解释器和超时。
- [run.ps1](../assets/example/run.ps1)：使用 Windows 的 `ssh.exe`、`scp.exe` 上传和执行，失败后仍下载摘要。
- [remote.py](../assets/example/remote.py)：运行两组用例，保存完整日志，生成最多 20 行摘要。

## 配置与执行

修改 `config.json`：

```json
{
  "user": "tester",
  "host": "192.0.2.10",
  "port": 22,
  "workDir": "/home/tester/remote-tests",
  "python": "python3",
  "envFile": "",
  "timeoutSeconds": 60
}
```

`192.0.2.10` 是文档示例地址，替换成实际主机。账号需要对工作目录有写权限。预先配置 SSH 密钥和 known_hosts；脚本使用非交互登录，认证失败直接报错。此样例支持主机名或 IPv4，工作目录不支持空格。

`envFile` 留空表示不加载额外环境；指定后，该文件必须存在，测试子进程先加载它，再使用配置的 Python。指定 `/opt/project/env.sh` 时，该路径指向远程文件。

在 Windows PowerShell 执行：

```powershell
powershell.exe -NoProfile -ExecutionPolicy Bypass -File .\run.ps1
```

脚本显示本轮 `RunId`。远程目录为 `<workDir>/<RunId>/`，完整文件包括：

```text
config.json
remote.py
driver.log
baseline.log
candidate.log
summary.log
```

本地只下载 `results/<RunId>/summary.log`，最多 20 行，不下载完整测试日志。

## 成功结果

输出格式如下，数字仅作格式示例：

```text
run_id=0123456789abcdef0123456789abcdef metric=CPU calculation ns warmup=2 measured=8
baseline rc=0 RESULT mean_ns=1300000.0 samples=8 check=PASS log=/home/tester/remote-tests/0123456789abcdef0123456789abcdef/baseline.log
candidate rc=0 RESULT mean_ns=250.0 samples=8 check=PASS log=/home/tester/remote-tests/0123456789abcdef0123456789abcdef/candidate.log
PASS: 2 cases; correctness and process exits checked; no SDK changes
```

测量范围仅包围计算表达式，不包含 SSH、上传、Python 启动和日志输出。只有正确性检查通过、两组进程退出码为 0，且分别输出一个 RESULT，才报告 PASS。

## 失败与补取日志

把 `envFile` 设置成不存在的路径，摘要会报告 `Missing envFile`。若单组超过 `timeoutSeconds`，管理器终止本轮子进程组；5 秒内不退出则强制终止，摘要标记 timeout。失败不会继续运行下一组。

无需重跑，按屏幕显示的实际 RunId 补取日志：

```powershell
powershell.exe -NoProfile -ExecutionPolicy Bypass -File .\run.ps1 -LogsOnly -RunId 0123456789abcdef0123456789abcdef
```

此命令只读取摘要；不会上传、构建或重新启动测试。若驱动尚未生成摘要，读取 `driver.log` 的前 20 行。SSH 传输错误与远程用例失败分别报告。

## 接入真实项目

在 `run_case()` 中替换测试命令，并将 RESULT 解析替换为项目实际输出解析；保持退出码、超时和完整日志记录。需要构建时增加独立构建阶段与构建日志，不能把构建耗时混入计算指标。

本样例上传的是三个本地文件，不包含自动拉仓库、JIT 缓存或 SDK 覆盖。接入这些功能时，按技能中的版本记录、缓存隔离和备份恢复约定实现；不应将本样例声明为已经验证了这些功能。

验证范围：Python 驱动已在临时 Linux 目录验证成功、环境文件缺失和超时三条路径；PowerShell 脚本通过语法检查。未执行 Windows 到目标机器的实机链路测试。
