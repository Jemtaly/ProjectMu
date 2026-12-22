# ProjectMu 乐谱 DSL 规格

版本：1.0（设计规范）

本文定义 ProjectMu 乐谱 DSL 的结构语法、配置作用域、`group` 定义与引用规则，以及乐谱内容的基本语义。除非另有说明，本文中的“必须”表示规范要求，“不得”表示规范禁止。

## 1. 设计目标

本 DSL 采用以下模型：

1. 整个文件是一个隐式的根 `group`，其名称为 `main`，用户不需要也不得显式写出 `group main`。
2. `group` 是唯一的组合与作用域抽象。
3. 一个 `group` 是有序项目序列。项目可以是配置修改、子 `group` 定义、小节或 `use` 引用。
4. 子 `group` 定义是声明项目，不直接加入输出序列；只有被 `use` 引用时才会展开。
5. 配置修改从出现位置开始生效，直到当前 `group` 结束或该配置项再次被修改。
6. 配置可以是定义位置捕获的值，也可以显式要求在调用位置从调用环境取得。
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

空格、制表符和空行没有音乐语义。它们可以用于分隔词法单元和改善排版。

结构语句的关键字仍必须位于一行的开始（允许前置空白），但关键字与其参数之间的空白可以包含换行。例如，下面的写法合法：

```mu
key
1=G

use
verse

group
verse
  1 2 3 4 |
end
```

结构语句完成后仍以换行或文件结束作为边界。但是，结构语句不能插入一个尚未结束的小节。因此，下面的写法无效：

```mu
1 2 3 | use verse
```

必须写成：

```mu
1 2 3 |
use verse
```

小节内容可以跨越多行；其中的换行只作为空白处理。小节由 `|` 明确结束。

### 2.3 注释

以一行第一个非空白字符开头的 `//` 表示整行注释。行内注释不是本版本语法的一部分。

```mu
// chorus begins here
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

### 3.3 保留关键字

以下单词在结构语句行首具有特殊含义，不得作为同一作用域中的 group 名称：

```text
group
use
end
key
meter
tempo
inherit
```

根 group 的内部名称为 `main`，仅用于实现和错误信息。源文件不得通过 `group main` 重新定义根 group。

## 4. 文件结构

### 4.1 group 项目

一个 group 的项目序列为：

```text
group-item ::= config-statement
             | group-definition
             | measure
             | use-statement
```

整个源文件等价于一个隐式根 group：

```text
document ::= group-item*
```

项目按源文件顺序排列。配置修改和 `group` 定义是声明项目；`measure` 和 `use-statement` 是输出项目。结构语句以换行结束。文件末尾可以没有额外换行。

### 4.2 配置语句

```text
config-statement ::= "key"   (key-value | "inherit") EOL
                   | "meter" (meter-value | "inherit") EOL
                   | "tempo" (tempo-value | "inherit") EOL
```

本规范使用以下名称：

| 语句 | 含义 |
| --- | --- |
| `key` | 简谱音高与实际音名之间的映射 |
| `meter` | 每小节的节拍数，例如 `4/4`、`6/8` |
| `tempo` | 每分钟节拍数（BPM） |

配置语句不使用 `=`。例如：

```mu
key 1=G
meter 4/4
tempo 137
```

配置值的语法为：

```text
key-value    ::= solfa "=" alpha accidental? octave-mark*
meter-value  ::= positive "/" positive
tempo-value  ::= positive
solfa        ::= "1" | "2" | "3" | "4" | "5" | "6" | "7"
alpha        ::= "A" | "B" | "C" | "D" | "E" | "F" | "G"
accidental   ::= "@" | "#"+ | "b"+
octave-mark  ::= "'"+ | ","+
positive     ::= nonzero digit*
nonzero      ::= "1".."9"
```

上述元语法中，`*` 表示重复零次或多次，`?` 表示可选一次。

`key-value` 中的升号或降号可以重复出现，但同一个值中不得混用升号和降号；还原号最多出现一次。八度标记可以重复出现，但不得混用撇号和逗号。例如 `1=F#`、`6=Cb`、`1=F##` 和 `1=C'` 都是合法形式。`key`、`meter` 和 `tempo` 只能使用与各自语句对应的值类型。

### 4.3 group 定义

```text
group-definition ::= "group" identifier EOL
                     group-item*
                     "end" EOL?
```

`group` 与 `identifier` 之间允许换行；`group` 的定义仍必须由同一层级的 `end` 结束。

示例：

```mu
group verse
  1 2 3 4 |
  5 6 7 1' |
end
```

`end` 结束最近开始的 `group`。根 group 由文件隐式提供，文件中不得出现 `end` 来结束根 group。

### 4.4 group 引用

```text
use-statement ::= "use" path EOL
```

`use` 与 `path` 之间允许换行。

示例：

```mu
use verse
use verse.chorus
```

`use` 必须作为独立语句出现，不得插入一个尚未结束的小节中。使用 `use` 之前，前面的乐谱内容必须已经形成完整的小节。

### 4.5 小节

小节与 `use-statement` 在 group 项目序列中处于同一层级：

```text
measure ::= element+ "|"
```

小节可以跨越多行，但不得包含结构语句。`|` 是小节的结束标记；每个小节都是当前 group 项目序列中的一个独立项目。

## 5. group 作用域与可见性

### 5.1 作用域

每个 group 拥有独立作用域。group 定义在其父 group 的作用域中注册。

group 只有在完整定义结束之后才可被引用。因此，定义顺序有意义：

```mu
group main_part
  1 2 3 |
end

use main_part
```

下面的写法无效，因为引用出现在定义之前：

```mu
use main_part

group main_part
  1 2 3 |
end
```

### 5.2 路径引用

当前作用域可以引用当前作用域中已经完成定义的 group，也可以使用限定路径引用任意层级的子作用域：

```mu
group verse
  group chorus
    1 2 3 |
  end
end

use verse.chorus
```

路径的每个组成部分都必须是前一个 group 中已经完成定义的直接子 group。

本规范不定义隐式的全局搜索。裸名称不会自动搜索所有后代作用域，也不会自动向父作用域回溯。需要跨层级引用时必须写出路径。

### 5.3 重名与循环

同一作用域中不得定义两个同名 group。不同作用域可以使用相同名称，但必须使用路径消除歧义。

group 引用不得形成循环。以下情况必须报错：`A -> A`、`A -> B -> A`。

## 6. 配置作用域

### 6.1 顺序生效

配置修改从出现位置开始影响后续语句：

```mu
key 1=C
1 2 3 |

key 1=G
4 5 6 |
```

前一个小节使用 `1=C`，后一个小节使用 `1=G`。

配置修改不会影响前面的语句，也不会自动影响其他无关 group。

### 6.2 group 定义的配置捕获

group 定义在 `group` 标题出现的位置捕获当前配置环境。捕获的是配置绑定表达式，而不是某个调用位置之后的动态状态；该 group 定义体内部的后续配置修改不改变这组外部捕获的绑定。

```mu
key 1=C

group riff
  1 2 3 |
end

key 1=G
use riff
```

`riff` 使用 `1=C`，因为它是在 `key 1=G` 之前定义的。定义声明不加入输出序列，上例只有最后的 `use riff` 会展开 `riff` 的小节。

### 6.3 调用位置继承

配置项可以显式写成 `inherit`：

例如：

```mu
group melody
  key inherit
  meter inherit
  tempo inherit

  1 2 3 4 |
end

key 1=D
meter 4/4
tempo 96
use melody
```

`melody` 在这次调用中使用 `1=D`、`4/4` 和 `96`。

`inherit` 的含义是：在该 group 被 `use` 的瞬间，从直接调用者的有效配置环境中取得同名配置项。调用者之后的配置修改不影响已经开始的这次调用。

```mu
key 1=G
use melody
key 1=D
```

上面的 `melody` 使用 `1=G`。

### 6.4 绑定表达式规则

每个配置项在 group 定义中保存为以下两种绑定之一：

```text
Literal(value)       固定字面值
CallerValue(name)    从调用者环境取得 name
```

规则如下：

1. `key 1=C` 保存为 `Literal(1=C)`。
2. `key inherit` 保存为 `CallerValue(key)`。
3. group 定义在声明点捕获当前作用域中的绑定表达式。
4. group 被调用时，`Literal` 直接生效，`CallerValue` 从直接调用者的有效环境解析。
5. group 内部后续的配置语句会覆盖此前的同名配置，并从该语句位置起生效。
6. 配置项没有值，或 `inherit` 无法从调用环境解析时，必须报错，不得静默使用任意默认值。

这个规则使以下两种意图明确区分：

```mu
// 捕获定义位置的值
key 1=C
group fixed
  1 2 3 |
end

// 绑定每次调用的位置
group reusable
  key inherit
  1 2 3 |
end
```

### 6.5 配置完整性

每个输出小节都必须有完整的 `key`、`meter` 和 `tempo` 有效值。

实现必须在生成音频前检查所有展开结果。缺少配置、无法解析 `inherit` 或配置值格式错误都属于错误，不得输出部分音频。

## 7. group 展开

### 7.1 展开顺序

一个 group 的输出序列由其项目按文本顺序展开得到：

1. 配置语句改变当前有效配置，但不产生输出项目；
2. group 定义注册一个可复用定义，但不产生输出项目；
3. 小节按照当前有效配置加入输出序列；
4. `use` 在当前位置递归展开目标 group，并将目标 group 展开的全部小节插入当前位置。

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

两次展开的输出相邻，但配置解析分别以各自的调用位置为准。

### 7.3 group 定义与 group 输出的区别

下面的 `intro` 和 `verse` 只声明可复用内容，不会把其中的小节自动加入根 group 的输出序列：

```mu
group intro
  1 2 3 |
end

group verse
  4 5 6 |
end
```

只有以下引用会将相应小节加入输出序列：

```mu
use intro
use verse
```

## 8. 乐谱语法

结构 DSL 不改变小节内部的数字简谱语法。小节支持以下元素。

### 8.1 音符与休止

| 语法 | 含义 |
| --- | --- |
| `1` 至 `7` | 音符 |
| `0` | 休止符 |
| `-` | 延续前一个音符的时值 |
| `#` | 升号，可重复使用 |
| `b` | 降号，可重复使用 |
| `@` | 还原号 |
| `'` | 升高一个八度，可重复使用 |
| `,` | 降低一个八度，可重复使用 |

升降号位于数字之前，八度标记位于数字之后：

```mu
#5  6,,  1'  @3
```

### 8.2 时值

| 语法 | 含义 |
| --- | --- |
| `/` | 将当前时值减半，可重复使用 |
| `.` | 附点，可重复使用 |
| `|` | 小节结束 |

无附加时值标记的音符或休止符默认占四分之一拍。每个 `/` 将时值除以二；每个 `.` 按附点规则增加时值。

小节的总时值必须与当前 `meter` 相符。

### 8.3 小节元素的形式语法

```text
element      ::= timed-note | braced | angled | rated
timed-note   ::= note time
note         ::= sao | rest | tied
sao          ::= accidental? solfa octave-mark?
rest         ::= "0"
tied         ::= "-"
time         ::= "/"* "."*
braced       ::= "{" element* "}"
angled       ::= "<" element* ">"
rated        ::= ratio element
ratio        ::= "[" positive (":" positive)? "]"
```

`measure` 至少包含一个 `element`，并以 `|` 结束。`use-statement` 不是 `element`，因此不得出现在小节内部。

### 8.4 组合元素

```text
<...>        将内部所有元素的时值减半
{...}        按原时值顺序组合内部元素
[n]element  将 element 作为 n 连音
[n:d]element 指定 n 连音对应 d 个基础单位
```

例如：

```mu
<12>
[3]{123}
[7:4]{1234567}
[3]<321>
```

`<...>`、`{...}` 和 `[n]...` 可以嵌套。

### 8.5 结构符号的职责

在新 DSL 中：

| 符号 | 职责 |
| --- | --- |
| `|` | 乐谱小节线 |
| `,` | 音符降八度标记 |
| `:` | 连音比例中的分隔符，例如 `[7:4]` |
| `.` | 音符附点 |
| `;` | 不是本规范中的结构符号 |

## 9. 错误条件

实现必须拒绝或明确报告以下错误：

1. 未闭合的 `group`；
2. 根作用域中的多余 `end`；
3. group 名称重复；
4. `use` 引用未定义或尚未完成定义的 group；
5. group 路径中存在不存在的中间节点；
6. 循环引用；
7. 结构语句与乐谱内容出现在同一行；
8. `use` 或配置修改出现在未结束的小节中；
9. 配置值格式错误；
10. `inherit` 无法从直接调用者环境解析；
11. 输出小节缺少 `key`、`meter` 或 `tempo`；
12. 小节时值与 `meter` 不匹配。

错误消息应包含源文件名称、行号和列号；引用错误还应包含完整的 group 路径。

## 10. 完整示例

```mu
key 1=G
meter 4/4
tempo 137

group verse
  1 2 3 4 |
  5 6 7 1' |
end

group chorus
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
