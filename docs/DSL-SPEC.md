# ProjectMu 乐谱 DSL 规格

版本：1.0（设计规范）

本文定义 ProjectMu 乐谱 DSL 的结构语法、配置作用域、`define` 定义、`scope` 即时作用域与 `use` 引用规则，以及乐谱内容的基本语义。除非另有说明，本文中的“必须”表示规范要求，“不得”表示规范禁止。

## 1. 设计目标

本 DSL 采用以下模型：

1. 整个文件是一个隐式的根 `group`，用户不需要显式写出外层 group。
2. group 是唯一的组合与作用域抽象；`define` 为其命名定义形式，`scope` 为其即时展开形式。
3. 一个 `group` 是有序项目序列。项目可以是配置修改、子 `define` 定义、`scope`、小节或 `use` 引用。
4. `define` 是声明项目，不直接加入输出序列；只有被 `use` 引用时才会展开。
5. 配置修改从出现位置开始生效，直到当前 `group` 结束或该配置项再次被修改。
6. 每个配置项的初始绑定都是 `inherit`。group 捕获定义位置的绑定：具体值保持不变，`inherit` 在每次展开时取直接调用者的值。
7. `use` 是有序项目，因此可以自然地与小节混写。

例如，以下内容的输出小节顺序就是“第一个小节、`verse.chorus` 展开的内容、第二个小节”：

```mu
1 2 3 - |
use verse.chorus
4 5 6 - |
```

## 2. 源文件与换行

### 2.1 编码

源文件必须使用 UTF-8 编码。实现必须接受 `LF` 和 `CRLF` 换行，并将其视为同一种换行。

### 2.2 空白

空格、制表符和换行都可以分隔词法单元。换行不是语句结束符，任何语句都不要求独占一行，文件末尾也不要求换行。

以下两种写法等价：

```mu
key 1=G meter 4/4 define verse begin 1 2 3 4 | end tempo 120 use verse scope begin tempo 96 use verse end 5 6 7 - |
```

```mu
key 1=G meter 4/4
define verse begin
  1 2 3 4 |
end

tempo 120
use verse
scope begin
  tempo 96
  use verse
end
5 6 7 - |
```

小节由 `|` 结束，换行不能替代小节线。`1 2 3 - | use verse` 合法，`1 2 use verse 3 - |` 不合法。

### 2.3 注释

在允许空白的位置，`//` 开始一条行注释，直到换行或文件结束。注释等同于空白，可以独占一行，也可以跟在语句或音符之后。注释中的 `|` 和 `end` 等符号不参与解析。

```mu
// 主歌
1 2 3 - | // 延长一拍
use chorus
```

## 3. 词法

### 3.1 标识符

标识符的形式为：

```text
identifier ::= letter (letter | digit | "_")*
letter     ::= "A".."Z" | "a".."z" | "_"
digit      ::= "0".."9"
```

`group` 名称区分大小写。`Verse` 和 `verse` 是不同名称。

### 3.2 路径

group 路径由一个或多个标识符组成，使用 `.` 分隔：

```text
path ::= identifier ("." identifier)*
```

例如：`verse`、`verse.chorus`、`library.common.intro`。

### 3.3 关键字

以下单词在结构语句中具有特殊含义：

```text
define
begin
scope
use
end
key
meter
tempo
inherit
```

## 4. 文件结构

### 4.1 group 项目

一个 group 的项目序列为：

```text
group-item ::= config-statement
             | group-definition
             | scope
             | measure
             | use-statement
```

整个源文件等价于一个隐式根 group：

```text
document ::= group-item*
```

项目按源文件顺序排列。配置修改和 `define` 定义是声明项目；`measure`、`scope` 和 `use-statement` 是输出项目。

### 4.2 配置语句

```text
config-statement ::= "key"   (key-value | "inherit")
                   | "meter" (meter-value | "inherit")
                   | "tempo" (tempo-value | "inherit")
```

本规范使用以下名称：

| 语句 | 含义 |
| --- | --- |
| `key` | 简谱音高与实际音名之间的映射 |
| `meter` | 拍号，例如 `4/4`、`6/8` |
| `tempo` | 每分钟节拍数（BPM） |

配置名与配置值之间不使用 `=`。例如：

```mu
key 1=G
meter 4/4
tempo 137
```

配置值的语法为：

```text
key-value    ::= sao "=" aao
meter-value  ::= positive "/" positive
tempo-value  ::= positive
solfa        ::= "1" | "2" | "3" | "4" | "5" | "6" | "7"
alpha        ::= "A" | "B" | "C" | "D" | "E" | "F" | "G"
sao          ::= accidental? solfa octave-mark?
aao          ::= alpha accidental? octave-mark?
accidental   ::= "#"+ | "b"+ | "@"
octave-mark  ::= "'"+ | ","+
positive     ::= nonzero digit*
nonzero      ::= "1".."9"
```

上述元语法中，`*` 表示重复零次或多次，`?` 表示可选一次。

`key-value` 的左右两侧分别遵循以下规则：升号或降号可以重复出现，但不得混用；还原号最多出现一次。八度标记可以重复出现，但不得混用撇号和逗号。例如 `1=F#`、`6=Cb`、`1=F##` 和 `1=C'` 都是合法形式。`key`、`meter` 和 `tempo` 只能使用与各自语句对应的值类型。

### 4.3 define 定义

```text
group-definition ::= "define" identifier "begin" group-item* "end"
```

示例：

```mu
define verse begin
  1 2 3 4 |
  5 6 7 1' |
end
```

`end` 结束最近开始的 `define` 或 `scope`。根 group 由文件隐式提供，文件中不得出现 `end` 来结束根 group。

### 4.4 scope 作用域

```text
scope ::= "scope" "begin" group-item* "end"
```

`scope` 与 `define` 使用相同的 group 内容和配置规则，但没有名称，也不会登记到全局定义表。它会在当前位置立即展开；其中的配置修改只在 `scope` 内有效，离开 `end` 后恢复调用者配置。

```mu
key 1=C
1 2 3 |

scope begin
  key 1=G
  4 5 6 |
end

7 1' 2' |
```

上例中第一个和第三个小节使用 `1=C`，`scope` 内的小节使用 `1=G`。

### 4.5 group 引用

```text
use-statement ::= "use" path
```

示例：

```mu
use verse
use verse.chorus
```

`use` 必须作为独立语句出现，不得插入一个尚未结束的小节中。使用 `use` 之前，前面的乐谱内容必须已经形成完整的小节。

### 4.6 小节

小节、`scope` 与 `use-statement` 在 group 项目序列中处于同一层级：

```text
measure ::= element+ "|"
```

小节可以跨越多行，但不得包含结构语句。`|` 是小节的结束标记；每个小节都是当前 group 项目序列中的一个独立项目。

## 5. group 定义与可见性

### 5.1 全局定义表

每个命名 group 由从根 group 开始的完整路径唯一标识，例如 `phrases.A`。所有定义按完整路径登记在同一张全局定义表中。

每层 `define` 为路径增加一个名称。匿名的 `scope` 隔离配置，但不增加路径层级。

### 5.2 路径引用

`use` 从其在源文件中所在的 group 开始查找，逐级向外直到根 group。每一层都将该层的完整路径与 `use` 给出的整条路径拼接，选择第一个已完成定义的匹配项。若所有层级都没有匹配项，则报错。

例如，在 `A.B` 中写 `use C.D`，依次查找 `A.B.C.D`、`A.C.D`、`C.D`。仅找到 `A.B.C` 不会阻止继续查找。引用在定义时绑定，不随调用位置改变。

```mu
key 1=C meter 4/4 tempo 120
define motif begin 1 2 3 - | end
define verse begin
  use motif
  define motif begin 4 5 6 - | end
  define ending begin use motif end
  use ending
end

use verse
use verse.motif
```

`verse` 中第一次 `use motif` 时，`verse.motif` 尚未定义，因此引用根层的 `motif`。`verse.ending` 中的 `use motif` 则引用上一层的 `verse.motif`。最终输出为 `1 2 3 - | 4 5 6 - | 4 5 6 - |`。

### 5.3 定义顺序与重名

group 只有在整个定义（包括对应的 `end`）完成后才加入全局定义表。因此，`use` 只能引用源文件中当前位置之前已经完整定义的 group。定义顺序有意义：

```mu
define A begin
  1 2 3 |
end

use A
```

下面的写法无效，因为 `A` 尚未完成定义：

```mu
use A

define A begin
  1 2 3 |
end
```

同一个完整路径不得定义两次。不同路径可以使用相同的最后一级名称，例如 `phrases.A` 和 `themes.A`。

沿引用链，每个被引用的 group 都比引用它的 group 更早完成定义，因此引用不可能形成循环。

## 6. 配置作用域

### 6.1 顺序生效

根 group 开始时，`key`、`meter` 和 `tempo` 的绑定均为 `inherit`。三个配置项相互独立。配置语句只修改同名项，从出现位置起影响当前 group 中后续的小节、定义和调用：

```mu
meter 3/4
tempo 120

key 1=C
1 2 3 |

key 6=G
4 5 6 |
```

前一个小节使用 `1=C`，后一个小节使用 `6=G`。

### 6.2 define 定义的配置捕获

`define` 捕获定义位置各配置项的绑定，作为该 group 的入口绑定。嵌套定义沿用同一规则。进入子 group 时不会把各项重新设为 `inherit`。

```mu
meter 4/4
tempo 120

define melody begin
  1 2 3 4 |
end

key 1=C
use melody

key 1=G
tempo 96
use melody
```

定义 `melody` 时尚未设置 `key`，因此它捕获的是 `key inherit`。两次展开分别使用 `1=C` 和 `1=G`。而 `meter` 和 `tempo` 已有具体值，两次展开都使用 `4/4` 和 `120`。

### 6.3 显式继承

当某项已有具体值时，可以用 `inherit` 恢复从直接调用者取值。直接调用者是执行本次 `use` 的 group，不一定是包含该定义的 group。

```mu
key 1=C
meter 3/4
tempo 120

define phrase begin
  1 2 3 |
  key inherit
  1 2 3 |
end

key 1=G
use phrase
```

第一个小节使用定义位置的 `1=C`，第二个小节使用调用位置的 `1=G`。若在 `key inherit` 之后定义子 group，子 group 捕获的是 `inherit`，不是这次展开得到的 `1=G`。

### 6.4 绑定表达式规则

每个配置项的绑定只有两种形式：

```text
Literal(value)       固定字面值
CallerValue(name)    从调用者环境取得 name
```

规则如下：

1. 根 group 中每一项 `name` 的初始绑定为 `CallerValue(name)`。
2. 指定具体值将该项绑定改为 `Literal(value)`，指定 `inherit` 将其改为 `CallerValue(name)`。
3. `define` 和 `scope` 均捕获当前位置的绑定。`define` 在每次 `use` 时展开，`scope` 以所在 group 为直接调用者立即展开。
4. 展开时，入口绑定和后续配置语句均按同一规则求值：`Literal` 取指定值，`CallerValue` 取本次调用开始时直接调用者的同名有效值。
5. group 内的配置修改不改变调用者的配置，也不改变该 group 下次展开时的入口绑定。

### 6.5 配置完整性

根 group 没有调用者，其初始有效配置为空。若直接调用者的某项没有有效值，继承该项的结果也没有有效值，不再向上查找。此时仍可在后续语句中设置该项。

配置完整性以输出小节为检查单位。展开到小节时，`key`、`meter` 和 `tempo` 必须都有有效值，否则必须在生成音频前报错，不得使用任意默认值或输出部分音频。

## 7. group 展开

### 7.1 展开顺序

一个 group 的输出序列由其项目按文本顺序展开得到：

1. 配置语句改变当前有效配置，但不产生输出项目；
2. `define` 注册一个可复用定义，但不产生输出项目；
3. `scope` 在当前位置立即展开其内容，其中的配置修改只在该 scope 内有效；
4. 小节按照当前有效配置加入输出序列；
5. `use` 在当前位置递归展开目标 group，并将目标 group 展开的全部小节插入当前位置。

例如：

```mu
1 2 3 - |
use verse.chorus
4 5 6 - |
```

等价于将 `verse.chorus` 的展开结果插入两个小节之间，而不是将它移动到文件末尾。

### 7.2 多次引用

每次 `use` 都创建一次独立的 group 实例：

```mu
use chorus
use chorus
```

两次展开的输出相邻。两次使用相同的入口绑定，其中的 `inherit` 分别从各自的调用位置取值。

### 7.3 define 与 scope 的输出区别

下面的 `intro` 和 `verse` 只声明可复用内容，不会把其中的小节自动加入根 group 的输出序列；`scope` 则会立即产生输出：

```mu
define intro begin
  1 2 3 |
end

define verse begin
  4 5 6 |
end
```

只有以下引用会将相应小节加入输出序列：

```mu
use intro
use verse
```

```mu
scope begin
  7 1' 2' |
end
```

## 8. 乐谱语法

结构 DSL 不改变小节内部的数字简谱语法。小节支持以下元素。

### 8.1 音符与休止

| 语法 | 含义 |
| --- | --- |
| `1` 至 `7` | 音符 |
| `0` | 休止符 |
| `-` | 延长前一个音符或休止符 |
| `#` | 升号，可重复使用 |
| `b` | 降号，可重复使用 |
| `@` | 还原号 |
| `'` | 升高一个八度，可重复使用 |
| `,` | 降低一个八度，可重复使用 |

升降号位于数字之前，八度标记位于数字之后：

```mu
#5
6,,
b1'
@3
```

升号、降号或还原号必须紧贴其后的唱名数字，不得在变音记号与数字之间插入空白。变音记号的作用对象是该小节中相同的唱名度数，不区分八度：从一个音符出现变音记号开始，到本小节结束或该唱名再次出现变音记号为止，后续相同唱名都沿用该变音值。`@` 将该唱名在当前小节中的变音值重置为自然音。进入下一小节时，全部唱名的临时变音状态重置；临时变音不会跨小节或跨 group 继承。

例如：

```mu
#3 <33'> @3 3' | #3 #3 ##3' b3 | 3 - - - |
```

第一小节中，第二个 `3` 和 `3'` 仍使用 `#3`；`@3` 之后的 `3'` 恢复自然音。第二小节的 `#3`、`##3'` 和 `b3` 表示在自然音基础上分别升高一个、两个半音和降低一个半音。第三小节重新开始，不继承第二小节的变音。

### 8.2 时值

| 语法 | 含义 |
| --- | --- |
| `_` | 将当前时值减半，可重复使用 |
| `.` | 附点，可重复使用 |
| `\|` | 小节结束 |

音符和休止符的基础时值为四分音符。每个 `_` 将时值减半；每个 `.` 按附点规则增加时值。例如，`1_` 表示八分音符，`1__` 表示十六分音符，`1_.` 表示附点八分音符。

设 `u` 为下划线数量，`d` 为附点数量，则 `note` 的时值为：

```text
四分音符 × 1 / 2^u × (2 - 1 / 2^d)
```

其中 `d = 0` 时附点因子为 `1`；因此一个附点为 `3/2`，两个附点为 `7/4`，三个附点为 `15/8`。语法要求所有下划线在附点之前，不能交错书写。时值标记属于紧随其前的音符、休止符或延音符。

小节总时值与当前 `meter` 不符时发出警告。

### 8.3 小节元素的形式语法

```text
element      ::= timed-note | braced | angled | rated
timed-note   ::= note time
note         ::= sao | rest | tied
rest         ::= "0"
tied         ::= "-"
time         ::= "_"* "."*
braced       ::= "{" element* "}"
angled       ::= "<" element* ">"
rated        ::= ratio element
ratio        ::= "[" positive (":" positive)? "]"
```

`measure` 至少包含一个 `element`，并以 `|` 结束。`use-statement` 不是 `element`，因此不得出现在小节内部。

延音符 `-` 不产生新的音高。它把自己的时值追加到展开后输出序列中紧邻的前一个音符或休止符；连续出现的多个 `-` 会继续追加到同一个前驱上。这里的“前一个”按 group 和 `use` 展开后的实际输出顺序判断，因此 group 边界本身不会自动切断延音。若延音符前没有可延长的音符或休止符（例如出现在整个乐谱的第一个输出元素，或前面只有不产生输出的空组合），则视为错误。

### 8.4 组合元素

| 语法 | 含义 |
| --- | --- |
| `<...>` | 将内部所有元素的时值减半 |
| `{...}` | 按原时值顺序组合内部元素 |
| `[n]element` | 将 element 作为 n 连音 |
| `[n:d]element` | 指定 n 连音对应 d 个基础单位 |

例如：

```mu
<12>
[3]{123}
[7:4]{1234567}
[3]<321>
```

`<...>`、`{...}` 和 `[n]...` 可以嵌套。

组合元素只改变内部元素的相对时值，不改变音符顺序：

1. `<...>` 将内部每个元素的时值乘以 `1/2`；嵌套多个 `<...>` 时因子继续相乘。
2. `{...}` 保持内部元素的时值不变，仅将它们作为一个连续序列组合。
3. `[n:d]element` 将 `element` 的全部时值乘以 `d/n`，即让 `n` 个等分单位占用 `d` 个原始单位的时间。
4. `[n]element` 省略 `d` 时，`d` 取不大于 `n` 的最大二次幂。例如 `[3]` 等价于 `[3:2]`，`[5]` 等价于 `[5:4]`，`[7]` 等价于 `[7:4]`。

组合因子与元素自身的 `_`、`.` 时值以及外层组合因子相乘。例如，`[3]<1_>` 的实际时值是四分音符 `1` 的 `1/2`（`_`）再乘 `1/2`（`<...>`），并再乘 `2/3`（三连音）。

## 9. 错误条件

实现必须拒绝或明确报告以下错误：

1. 未闭合的 `define` 或 `scope`；
2. 根作用域中的多余 `end`；
3. group 完整路径重复；
4. `use` 按 §5.2 逐级查找到根 group，仍未找到与整条路径匹配且在引用前已完成定义的 group；
5. 结构语句出现在未结束的小节中；
6. 配置值格式错误；
7. 输出小节缺少 `key`、`meter` 或 `tempo`；
8. 延音符没有可延长的前驱音符或休止符。

错误消息应包含源文件名称、行号和列号；引用错误还应包含完整的 group 路径。

## 10. 完整示例

```mu
key 1=G
meter 4/4
tempo 137

define verse begin
  1 2 3 4 |
  5 6 7 1' |
end

define chorus begin
  key inherit
  meter inherit
  tempo inherit

  <56> <32> 3 <23> |
  <56> <32> 3 <23> |
end

1 1 2 2 |
use verse
use chorus

key 1=D
use chorus
```

展开顺序为：

1. 根 group 中的 `1 1 2 2`；
2. `verse`，使用定义位置捕获的 `1=G, 4/4, 137`；
3. 第一次 `chorus`，使用调用位置的 `1=G, 4/4, 137`；
4. `key 1=D` 之后的第二次 `chorus`，使用 `1=D, 4/4, 137`。
