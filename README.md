# ProjectMu

ProjectMu 是一个用于通过简谱生成 .wav 格式音频文件的工具。

ProjectMu is a tool for generating audio files in .wav format from numbered musical notations.

## 演示

以下为《悲怆奏鸣曲》第二乐章示例乐谱的有声演示。

- 钢琴键盘模式

  https://github.com/user-attachments/assets/4de5f1e2-0881-4aef-968e-838836fabff1

- 原谱高亮模式

  https://github.com/user-attachments/assets/dce756a6-3c02-402f-a6a0-ea1ab5064fea

## 安装和使用

克隆当前仓库：

```bash
git clone https://github.com/Jemtaly/ProjectMu
cd ProjectMu
```

使用 `pip` 安装：

```bash
python -m pip install .
```

如果想要启用音频播放功能（需要额外安装 `pyaudio`）可使用以下命令安装：

```bash
python -m pip install ".[play]"
```

或者使用 `pipx` 安装（推荐）：

```bash
pipx install .          # 基本安装
pipx install ".[play]"  # 启用音频播放功能
```

注意：在部分 Linux 环境下安装 `pyaudio` 可能需要系统层面的 PortAudio 开发库（具体以你的发行版/包管理器为准）。

安装完成后，你可以直接使用 `mu` 命令查看帮助信息：

```bash
mu -h
```

如果是通过 `pip` 安装，也可以使用以下方式：

```bash
python -m mu -h
```

输出:

```
usage: mu [-h] (-o OUTPUT | -s | -p)
          [-t {sine,detuned,square,triangle,sawtooth}] [-r SAMPLE_RATE]
          [-w {1,2}] [-a ATTACK] [-d DECAY] [-v VOLUME]
          filename

ProjectMu - A Numbered Musical Notation Tool

positional arguments:
  filename              path to the input numbered notation score file

options:
  -h, --help            show this help message and exit
  -o OUTPUT, --output OUTPUT
                        output wav file path
  -s, --score           play with score highlighting
  -p, --piano           play with piano display
  -t TIMBRE, --timbre TIMBRE
                        timbre of the output sound (choices:
                        sine, detuned, square, triangle, sawtooth,
                        default: sine)
  -r SAMPLE_RATE, --sample-rate SAMPLE_RATE
                        sample rate of the output sound (default: 44100)
  -w {1,2}, --sample-width {1,2}
                        sample width of the output sound (default: 2)
  -a ATTACK, --attack ATTACK
                        attack time of the output sound (default: 0.02)
  -d DECAY, --decay DECAY
                        decay time of the output sound (default: 0.02)
  -v VOLUME, --volume VOLUME
                        volume of the output sound (default: 0.8)
```

你可以通过以下命令将简谱文件 `examples/Bad Apple!!.μ` 转换为音频文件 `Bad Apple!!.wav`：

```bash
mu -o 'Bad Apple!!.wav' --timbre square 'examples/Bad Apple!!.μ'
```

如果安装了 `pyaudio`，你也可以直接播放音频：

```bash
mu --score --timbre square 'examples/Bad Apple!!.μ'
```

或

```bash
mu --piano --timbre square 'examples/Bad Apple!!.μ'
```

`--output`、`--score` 和 `--piano` 互斥，必须选择其中一个。`--piano` 显示钢琴键盘，`--score` 可跟随原谱播放，高亮当前音符、休止符或延长符。

## 简谱语法

### 示例

配置语句和 `define` 定义按源文件顺序组成乐谱，`use` 会在当前位置展开对应的 group：

```mu
key 1=G
meter 3/4
tempo 88

define grace begin
  0 0 <5,1> |
  1 - [3]<321> | 3 - <32> | 1 - 6, |
end

use grace
use grace // 重复主题
```

完整的 DSL 规格见 [docs/DSL-SPEC.md](docs/DSL-SPEC.md)。更多示例见 [examples](examples)。

### 音符语法

| 符号           | 说明                                           |
| -------------- | ---------------------------------------------- |
| `1` ~ `7`  | 音符                                           |
| `0`          | 休止符                                         |
| `#`          | 升号（加在数字前）                             |
| `b`          | 降号（同上）                                   |
| `@`          | 还原号（同上）                                 |
| `'`          | 将当前音符升高八度（加在数字后）               |
| `,`          | 将当前音符降低八度（同上）                     |
| `-`          | 延续前一个音符                                 |
| `.`          | 附点                                           |
| `_`          | 将当前时值减半，可重复使用，如 `1_`、`1__` |
| `<...>`      | 将其中所有元素的时值减半                       |
| `{...}`      | 组合其中的元素                                 |
| `[n]{...}`   | `n` 连音                                     |
| `[n:d]{...}` | 指定基础单位为 `d` 的 `n` 连音             |
