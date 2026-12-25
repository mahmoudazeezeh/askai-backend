# Assembly Lab | مرجع توليد كود 8086 بأسلوب المختبر

**تعليمات للموديل** — استخدم هذا الملف مرجعًا عند حل أسئلة المختبر. اقرأ المطلوب وحدّد أقرب مثال من الصور الـ44، ثم أرجع حل السؤال وحده. الأمثلة مستقلة عن بعضها.

## كيف تكتب الإجابة

1. أخرج برنامجًا واحدًا داخل كتلة `asm`، من أول توجيه حتى `end` أو `end main`. لا تكتب شرحًا أو تعليقات أو عنوانًا أو أمثلة تشغيل في الإجابة، إلا إذا طلبها المستخدم. إذا طلب جزءًا محددًا فأعطه ذلك الجزء فقط.
2. استخدم أسلوب 8086 في DOS مع MASM/TASM و`.model small` و`.data` و`.code` و`main:` وتهيئة `DS`. التزم بالمسجلات والأسماء والقفزات القصيرة في المثال الأقرب. لا تستبدلها بمكتبات أو ماكرو أو تعليمات 32 بت أو صيغة NASM. اكتب تعليمة واحدة في كل سطر.
3. إذا طلب نسخ مثال بعينه، انقل كتلة المرجع الخاصة به بلا تعليقات. إذا طلب حل سؤال جديد، حافظ على أسلوب المثال وغيّر فقط ما يحتاجه السؤال، بما فيه عرض البيانات وحالات الحدود. نص السؤال يحدد الطباعة والإدخال والألوان والمدى. لا تضف رسائل أو حلقات أو إجراءات غير مطلوبة.
4. ميّز بين «خزّن الناتج في مسجل» و«اطبع الناتج». في الحالة الأولى لا تضف طباعة. عند طلب الناتج في `AX` راقب أن `mov ah, 4ch` يغيّر نصفه العلوي عند الخروج. افحص النتيجة قبل الخروج أو احفظها إذا لزم.
5. لا تخلط أمثلة الملف. عند استخدام `call` ضمّن جسم كل روتين مرة واحدة، واجعل الخروج من الروتين عبر `ret`، واقفز عن الأجسام عند انتهاء `main`. لا تُخرج عبارة مثل «الباقي كما سبق».
6. قبل الإجابة، راجع داخليًا عرض المسجلات، التحويل من وإلى ASCII، حفظ القيم عبر المقاطعات، توازن المكدس، حدود الحلقات، ومسار الخروج. لا تعرض هذه المراجعة في الإجابة.

## كيف تختار المكدس (Stack)

اسأل أولًا عمّا تُمثّله الخانات، ثم عمّا ستطبع. `123` في سؤال إيجاد أكبر رقم تعني ثلاث قيم هي 1 و2 و3. في سؤال المقارنة مع 100 تعني عددًا واحدًا قيمته 123.

| علامة في السؤال | طريقة الحل الأقرب للصور | هل تكتب `.stack` في نمط المختبر؟ |
|---|---|---|
| حرف، خانة واحدة، عدّ المحارف، تكرار، مقارنة، نص بالترتيب | `int 21h` مع مسجلات أو مصفوفة و`SI/DI` | لا في الأمثلة 1–12 البسيطة و14 |
| سطر أرقام منفردة، مثل `2345` في Max/Min/Avg | اقرأ كل خانة مستقلة. لا تضرب المجموع في 10 لتكوين عدد واحد | لا، راجع 9 |
| عدد متعدد الخانات، والمطلوب مقارنته أو طباعة كلمة فقط | `sum = sum * 10 + digit` ثم `cmp` ورسالة | لا، راجع 16 |
| طباعة نص رقمي محفوظ كما أُدخل، بما فيه الأصفار الأولى | اطبع النص مباشرة أو مرّ عليه بمؤشر | لا يلزم عكسه |
| ناتج عددي قد يحتوي عدة خانات ويُطبع عشريًا | اقسم على 10، خزّن البواقي بـ`push ax` ثم استرجعها بـ`pop ax` | نعم، راجع مثال الطباعة ثم 17–19 |
| عكس String | `push ax` لكل حرف و`pop dx` بعدد الأحرف | نعم، راجع 15 |
| طلب Subroutine أو تكرار روتين القراءة والطباعة بـ`call/ret` | عنوان الرجوع يُحفظ على المكدس حتى لو لم توجد `push` صريحة | نعم، راجع 17–19 و25 |
| رسم نقطة، خط، شكل، حركة أو منحنى | احفظ وضع الشاشة بـ`push ax` واستعده بـ`pop ax` | نعم في كل قوالب الرسم 20–25 |
| ضرب 16 بت | `mul bx` يعطي `DX:AX`. عرض الضرب وحده لا يتطلب دفع النتائج | مثال 13 يصرّح بـ`.stack 100h` دون دفع يدوي |

**فرق مهم** — كلمة «لا» في الجدول تعني أن المثال الدراسي يحذف توجيه `.stack` ولا يستعمل مكدسًا صريحًا لمعالجة البيانات. المقاطعات نفسها تستخدم `SS:SP`. عند تجهيز برنامج EXE مستقل يتطلب مكدسًا مهيأً صرّح به بحسب بيئة الربط. في MASM/TASM يختلف `.stack 100` العشري عن `.stack 100h` الذي يحجز 256 بايت. انتبه لسعة المكدس مع النصوص الطويلة.

### إذا طلب المستخدم مطابقة الصور حرفيًا

الكتل الآتية مرجع منسّق. للمطابقة مع الأسطر الظاهرة تحديدًا، انتبه إلى هذه المواضع عند النسخ فقط.

- في 15، السطر `jcxz end_prog` مشطوب في الصورة. أبقِه عند توليد حل يقبل نصًا فارغًا.
- في نسخة `call` من 17، تنتهي الدالة في الصورة 30 بالترتيب `jmp pt` ثم `ret` ثم `ex:` ثم تعليمات الخروج. القفزة بعد `call Pntnum` هي `jmp ex`. في النسخة المجمّعة أدناه استُخدم ترتيب السؤال 18 ليعمل الرجوع إلى المستدعي.
- في 19، تأتي `ag:` في الصورة مباشرة بعد `mov cl, num`. السطران `cmp cl, 0` و`je xt` إضافة لحالة الصفر.
- في 21 و24 و25، احتفظنا بحدود الرسم الموجودة في الكود، ووضعنا الفروق عن السؤال أو الشاشة في النص المحيط.

## مفاتيح اختيار الأوامر

| المطلوب | الأوامر أو المسجلات |
|---|---|
| قراءة حرف ظاهر / مخفي | `AH=01h` / `AH=07h` ثم `int 21h`، الحرف في `AL`. Enter قيمته `13` عشريًا، أي `0Dh` |
| طباعة حرف / نص | `AH=02h` والحرف في `DL` / `AH=09h` و`DS:DX` يشير إلى نص ينتهي بـ`$`، ثم `int 21h` |
| طباعة الرمز `$` نفسه | `DL=24h` وخدمة الحرف، كما في 2 |
| خانة ASCII إلى قيمة / العكس | `sub al, 30h` / `add dl, 30h`. التحويل العكسي صالح لخانة من 0 إلى 9 فقط |
| حرف إنجليزي صغير إلى كبير | `sub al, 20h` أو `sub bl, 20h` عندما يكون المدخل بين `'a'` و`'z'` |
| المرور على نص أو تخزين نسخة | `SI` للقراءة، `DI` للكتابة. افحص `13` إذا خُزّن Enter، أو `'$'` للنص المنتهي به |
| المقارنة | `je/jz` للتساوي، `jne/jnz` للاختلاف، `ja/jb` و`jae/jbe` لغير الموقّع. `jns` يفحص إشارة النتيجة |
| الضرب والقسمة غير الموقّعين | `mul bl` يحسب `AL × BL → AX`. `div bl` يقسم `AX` ويضع الخارج في `AL` والباقي في `AH`. مع معامل Word القسمة على `DX:AX` والخارج في `AX` والباقي في `DX` |
| الرسم | `int 10h` مع `AH=0Ch` و`AL` للون و`CX=x` و`DX=y`. استخدم `int 21h` للإدخال والخروج |

إذا لم يحدّد السؤال خلاف ذلك، فالأمثلة تفترض إدخالًا صالحًا ضمن حجم المصفوفة أو المسجل. لا تقسّم على صفر. صفّر `AH` عند توسيع عدد Byte غير موقّع إلى `AX` قبل القسمة، أو `DX` عند توسيع Word إلى `DX:AX`. لا تمسح نصفًا يحمل جزءًا حقيقيًا من المقسوم. احفظ الناتج قبل تحميل وظيفة DOS في `AH` أو طباعة رسالة قد تغيّر `AL`.

## فهرس الصور بالترتيب

| الصور | الانتقال إلى السؤال |
|---|---|
| 01–08 | [1 العدّ](#t1) · [2 الدولار](#t2) · [3 الحرف الكبير](#t3) · [4 التكرار](#t4) · [5 حالة الحرف](#t5) · أنماط العنونة · [6 تحويل نص](#t6) · [7 كلمة المرور](#t7) |
| 09–18 | تكملة 7 · [8 عدّ a](#t8) · [9 أكبر وأصغر ومتوسط](#t9) · [10 جمع 8 بت](#t10) · [11 الحمل والجمع](#t11) · [12 طرح](#t12) |
| 19–30 | [13 الضرب](#t13) · [14 حذف حروف العلة](#t14) · [15 العكس](#t15) · [16 قراءة عدد](#t16) · القسمة والطباعة · [17 جمع عددين](#t17) · بداية [18 القسمة](#t18) |
| 31–44 | تكملة 18 · [19 القواسم](#t19) · تجهيز الرسم · [20 نقطة](#t20) · [21 خط](#t21) · [22 مستطيل](#t22) · [23 حركة](#t23) · [24 مستقيمان](#t24) · [25 منحنى](#t25) |

**طريقة النقل** — جُمعت الأجزاء المتتابعة وحُذفت التعليقات من الكود وفُصلت التعليمات المكتوبة على سطر واحد. نُقلت الأفكار المكتوبة على الصور وأمثلة النتائج إلى النص المحيط بالكود. وُحّدت المسافات وبعض الأسماء، وأُكملت الترويسات والنهايات المقتطعة والروتينات المحال إليها لتسهيل النسخ. ملاحظات الفروق تميّز سلوك الصورة عن المطلوب عند حل سؤال جديد. لا تعتبر كل حدود الأمثلة شروطًا عامة.

<a id="t1"></a>

## Task 1 — عدّ الأرقام المدخلة

**الصور 01**

> Write a program that counts the entered numbers. If numbers are greater than nine, print: More than 9.

عدّ كل ضغطة قبل Enter في `CL`. لا تحوّل السلسلة إلى عدد. يفترض السؤال إدخال أرقام فقط. مثال `1234` يعطي `4` وعشر خانات تعطي `MORE THAN 9!`.

```asm
dosseg
.model small
.data
msg db "enter your group of number:", 10, 13, "$"
msg1 db "MORE THAN 9!", 10, 13, "$"
.code
main:
mov ax, @data
mov ds, ax

mov dx, offset msg
mov ah, 9
int 21h
mov cx, 0

rd:
mov ah, 1
int 21h
cmp al, 13
je pnt
inc cl
jmp rd

pnt:
cmp cl, 9
ja print_msg
mov dl, cl
add dl, 30h
mov ah, 2
int 21h
jmp exit

print_msg:
mov dx, offset msg1
mov ah, 9
int 21h

exit:
mov ah, 4ch
int 21h
end main
```

<a id="t2"></a>

## Task 2 — طباعة رمز الدولار

**الصور 02**

> Print a number with a dollar sign.

يطبع النص `15` أولًا، ثم يطبع رمز الدولار كحرف ليظهر `15$`.

```asm
dosseg
.model small
.data
num db "15", "$"
.code
main:
mov ax, @data
mov ds, ax

mov dx, offset num
mov ah, 9
int 21h

mov dl, 24h
mov ah, 2
int 21h

exit:
mov ah, 4ch
int 21h
end main
```

<a id="t3"></a>

## Task 3 — تحويل حرف صغير إلى كبير

**الصور 02**

> Ask the user to enter a character then print the capital of it.

مثال `h → H`. الفرق بين `61h` و`41h` هو `20h`. أُكملت نهاية البرنامج المقتطعة.

```asm
dosseg
.model small
.data
ms db "Enter a character", 10, 13, "$"
.code
main:
mov ax, @data
mov ds, ax

mov ah, 9
mov dx, offset ms
int 21h

mov ah, 1
int 21h
sub al, 20h
mov dl, al
mov ah, 2
int 21h

mov ah, 4ch
int 21h
end
```

<a id="t4"></a>

## Task 4 — تكرار حرف بعدد محدد

**الصور 03**

> Write a program that asks the user to enter a character and a number, then prints that character as many times as the number.

احفظ الحرف في `BL` قبل قراءة الرقم. يبقى العدّاد `CL` بصيغة ASCII ولذلك نقارنه مع `30h`. مثال `s` ثم `4` يطبع `ssss`.

```asm
dosseg
.model small
.data
msg1 db "enter a character: ", 10, 13, "$"
msg2 db "enter a number: ", 10, 13, "$"
space db " ", 10, 13, "$"
.code
main:
mov ax, @data
mov ds, ax

mov dx, offset msg1
mov ah, 9
int 21h
mov ah, 1
int 21h
mov bl, al

mov dx, offset space
mov ah, 9
int 21h
mov dx, offset msg2
mov ah, 9
int 21h
mov ah, 1
int 21h
mov cl, al

ag:
cmp cl, 30h
je exit
mov ah, 2
mov dl, bl
int 21h
dec cl
jmp ag

exit:
mov ah, 4ch
int 21h
end
```

<a id="t5"></a>

## Task 5 — تمييز حالة الحرف

**الصور 04**

> Write a program that takes a character as input. If the character is lowercase, print 'small'. If it is uppercase, print 'capital'.

المثال يفترض حرفًا إنجليزيًا. `r` يعطي `char is small` و`E` يعطي `char is capital`. لا تعتمد على حد `60h` وحده إذا كان الإدخال يشمل رموزًا.

```asm
dosseg
.model small
.data
msg1 db "enter char :", 10, 13, "$"
msgsmall db "char is small", 10, 13, "$"
msgcap db "char is capital", 10, 13, "$"
.code
main:
mov ax, @data
mov ds, ax

mov dx, offset msg1
mov ah, 9
int 21h
mov ah, 1
int 21h
cmp al, 60h
ja lsmall

mov dx, offset msgcap
mov ah, 9
int 21h
jmp ex

lsmall:
mov dx, offset msgsmall
mov ah, 9
int 21h

ex:
mov ah, 4ch
int 21h
end
```

## Addressing Modes — الصورة 05

| النمط | مثال من الورقة | المعنى |
|---|---|---|
| Immediate | `mov ax, 7` | قيمة ثابتة |
| Register | `mov ax, bx` | نقل بين مسجلين |
| Direct | `mov ax, [200]` | إزاحة مباشرة في الذاكرة |
| Indirect | `mov si, 100h` ثم `mov ax, [si]` | العنوان في `SI` أو `DI` أو `BX` أو `BP` |
| Based | `mov ax, [bx+6]` | أساس وإزاحة، مثل `6[bx]` أو `[bx]+6` |
| Index | `mov ax, [si+2]` | فهرس وإزاحة |
| Base-Index | `mov ax, [si+bx+3]` | أساس وفهرس وإزاحة |

المقطع الافتراضي لعناوين الذاكرة هو `DS` عند استخدام `BX/SI/DI` دون `BP`. عند وجود `BP` يكون الافتراضي `SS`. لا يعني استعمال مؤشر ذاكرة أنّ السؤال يحتاج إلى تعليمات `push/pop`.

<a id="t6"></a>

## Task 6 — إنشاء نص جديد بحروف كبيرة

**الصور 06**

> Write a program to allow the user to enter a string (small characters) and create a new string with equivalent capital characters, store it then print it.

المصفوفة الأولى تحفظ المدخل مع Enter والثانية تحفظ الأحرف الكبيرة ثم `$`. أعد `SI` لأول عنصر قبل التحويل. المثال `abcd → ABCD`. يتسع كل مخزن هنا لـ99 حرفًا وعلامة نهاية، ويفترض الكود حروفًا صغيرة فقط.

```asm
dosseg
.model small
.data
msg1 db "enter a string of character: ", 10, 13, "$"
str1 db 100 dup(?)
str2 db 100 dup(?)
.code
main:
mov ax, @data
mov ds, ax

mov dx, offset msg1
mov ah, 9
int 21h
mov si, offset str1

L1:
mov ah, 1
int 21h
mov [si], al
inc si
cmp al, 13
jnz L1

mov si, offset str1
mov di, offset str2

L2:
mov bl, [si]
cmp bl, 13
jz pt
sub bl, 20h
mov [di], bl
inc si
inc di
jmp L2

pt:
mov bh, "$"
mov [di], bh
mov ah, 9
mov dx, offset str2
int 21h

mov ah, 4ch
int 21h
end
```

<a id="t7"></a>

## Task 7 — مقارنة كلمة المرور وإخفاء الأحرف

**الصور 07–09**

> Write a program that asks the user to enter a password. Store the input in memory. If the input matches, display "Correct password", otherwise display "Error!!".

قارن `pasw` و`str1` حرفًا حرفًا. افحص الاختلاف قبل فحص النهاية حتى لا تقبل بادئة قصيرة. تنتهي الكلمتان بالعدد `13`. المثال `abc123` صحيح و`ddsss` خطأ. هذا تمرين صفّي بمثال ثابت.

```asm
dosseg
.model small
.data
msg1 db "Enter the password: ", 10, 13, "$"
pasw db "abc123", 13
str1 db 100 dup(?)
erro db "Error!!", 10, 13, "$"
crr db "Correct password", 10, 13, "$"
.code
main:
mov ax, @data
mov ds, ax

mov dx, offset msg1
mov ah, 9
int 21h
mov si, offset str1

L1:
mov ah, 1
int 21h
mov [si], al
inc si
cmp al, 13
jnz L1

mov si, offset pasw
mov di, offset str1

L2:
mov bl, [si]
cmp bl, [di]
jnz err1
cmp bl, 13
jz corr
inc si
inc di
jmp L2

err1:
mov dx, offset erro
mov ah, 9
int 21h
jmp ex

corr:
mov dx, offset crr
mov ah, 9
int 21h
jmp ex

ex:
mov ah, 4ch
int 21h
end
```

### تكملة الصورة 09 — طباعة نجمة بدل كل ضغطة

استبدل حلقة `L1` فقط. تُحفظ قيمة `AL` في `CL` أثناء الطباعة. في الصورة تُطبع نجمة حتى عند Enter لأن المقارنة تأتي بعدها. إذا طُلبت نجمة لكل حرف فقط، تجاوز طباعة النجمة عند `13` مع تخزين علامة النهاية. للإخفاء دون نجوم يكفي تبديل `AH=1` إلى `AH=7` في الحلقة الأولى.

```asm
L1:
mov ah, 7
int 21h
mov cl, al
mov dl, "*"
mov ah, 2
int 21h
mov al, cl
mov [si], al
inc si
cmp al, 13
jnz L1
```

<a id="t8"></a>

## Task 8 — عدد مرات ظهور الحرف a

**الصور 09–10**

> Count the number of 'a' character in an input string and display the result.

اقرأ النص ثم أعد `SI` إلى البداية. قارن كل حرف أولًا مع Enter ثم مع `61h`، وزد `CL` فقط عند التطابق. `assembly lab → 2` و`rrreess → 0` و`aaaa → 4`. تكفي الطباعة هنا إلى 9 فقط. إذا زاد العدّ، اطبع `CL` كعدد متعدد الخانات.

```asm
dosseg
.model small
.data
msg1 db "Enter the word: ", 10, 13, "$"
str1 db 100 dup(?)
.code
main:
mov ax, @data
mov ds, ax

mov dx, offset msg1
mov ah, 9
int 21h
mov si, offset str1

L1:
mov ah, 1
int 21h
mov [si], al
inc si
cmp al, 13
jnz L1

mov si, offset str1
mov cl, 0

L2:
mov bl, [si]
cmp bl, 13
jz pnt
cmp bl, 61h
jnz skip_inc
inc cl

skip_inc:
inc si
jmp L2

pnt:
add cl, 30h
mov dl, cl
mov ah, 2
int 21h

ex:
mov ah, 4ch
int 21h
end
```

<a id="t9"></a>

## Task 9 — أكبر رقم وأصغر رقم والمتوسط والباقي

**الصور 11–13**

> Find Max, Min, and Average of entered numbers.

خزّن الخانات كما هي. `CL` للأكبر و`CH` للأصغر بصيغة ASCII. اطرح `30h` من نسخة في `DL` قبل جمعها في `sum`. عند إدخال `2345` يكون المجموع 14 والعدد 4، فيظهر أكبر رقم 5 وأصغر رقم 2 والمتوسط الصحيح 3 والباقي 2. المثال يفترض 1–50 خانة، وباقيًا لا يتجاوز 9 عند الطباعة المباشرة. عند السماح بإدخال فارغ افحص `count` قبل الدخول في `L2`.

```asm
dosseg
.model small
.data
msg1 db "Enter the numbers: ", 10, 13, "$"
m_txt db "MAX= ", 10, 13, "$"
n_txt db "min= ", 10, 13, "$"
avg_txt db "avg: DIV= ", 10, 13, "$"
rem_txt db "rem= ", 10, 13, "$"
nums db 50 dup(?)
sum dw 0
count db 0
.code
main:
mov ax, @data
mov ds, ax

mov dx, offset msg1
mov ah, 9
int 21h
mov si, offset nums

L1:
mov ah, 1
int 21h
cmp al, 13
jz start_calc
mov [si], al
inc si
inc count
jmp L1

start_calc:
mov si, offset nums
mov cl, 30h
mov ch, 39h
mov bl, count

L2:
mov al, [si]
mov dl, al
sub dl, 30h
mov dh, 0
add sum, dx

cmp al, cl
jbe skip_max
mov cl, al

skip_max:
cmp al, ch
jae skip_min
mov ch, al

skip_min:
inc si
dec bl
jnz L2

mov dx, offset m_txt
mov ah, 9
int 21h
mov dl, cl
mov ah, 2
int 21h

mov dx, offset n_txt
mov ah, 9
int 21h
mov dl, ch
mov ah, 2
int 21h

mov dx, offset avg_txt
mov ah, 9
int 21h
mov ax, sum
div count
mov bl, ah
mov dl, al
add dl, 30h
mov ah, 2
int 21h

mov dx, offset rem_txt
mov ah, 9
int 21h
mov dl, bl
add dl, 30h
mov ah, 2
int 21h

ex:
mov ah, 4ch
int 21h
end
```

<a id="t10"></a>

## Task 10 — جمع قيمتين 8 بت

**الصور 14**

> ADD two 8-bit numbers and store the result in AL.

تقرأ الصورة خانة لكل مدخل وتنسخ الناتج من `AL` إلى `BL` قبل طباعة الرسالة، ثم تعيده. مثال `2 + 3 = 5`. إذا كان مجموع الخانتين 10 أو أكثر، فلا تكفي إضافة `30h` مرة واحدة.

```asm
dosseg
.model small
.data
msg1 db "Enter first numbers: ", 10, 13, "$"
msg2 db "enter secont num ", 10, 13, "$"
msg3 db "sum=", 10, 13, "$"
space db " ", "$"
.code
main:
mov ax, @data
mov ds, ax

mov dx, offset msg1
mov ah, 9
int 21h
mov ah, 1
int 21h
sub al, 30h
mov bl, al

mov dx, offset space
mov ah, 9
int 21h
mov dx, offset msg2
mov ah, 9
int 21h
mov ah, 1
int 21h
sub al, 30h
add al, bl
mov bl, al

mov dx, offset msg3
mov ah, 9
int 21h
mov al, bl
mov dl, al
add dl, 30h
mov ah, 2
int 21h

ex:
mov ah, 4ch
int 21h
end
```

<a id="t11"></a>

## Task 11 — جمع 16 بت مع حمل، ومثال جمع خانتين

**الصور 15–16**

> ADD two 16-bit numbers, such that you have a Carry. Store the result in AX.

إذا لم يطلب إدخالًا من المستخدم، استخدم القيم الثابتة. بعد `add ax, bx` مباشرة يكون `AX=0000h` و`CF=1` لأن الناتج الكامل `10000h`.

```asm
dosseg
.model small
.data
.code
main:
mov ax, @data
mov ds, ax

mov ax, 0FFFFh
mov bx, 0001h
add ax, bx

exit:
mov ah, 4ch
int 21h
end main
```

### النسخة الثانية في الصور — إدخال عددين من خانتين

اقرأ العشرات والآحاد في `BH/BL` ثم `CH/CL`. مثال الشاشة `23 + 33 = 56`. هذه النسخة تجمع الخانات مستقلة وتنجح عندما لا تحتاج أي خانة إلى حمل. لا تستخدمها لجمع عام مثل `28 + 37`. استعمل طريقة Task 17 إذا كان المطلوب جمع عددين عشريين مع احتمال حمل بين الخانات.

```asm
dosseg
.model small
.data
msg1 db "Enter first numbers: ", 10, 13, "$"
msg2 db "enter second num: ", 10, 13, "$"
res_msg db "sum=", 10, 13, "$"
.code
main:
mov ax, @data
mov ds, ax

mov dx, offset msg1
mov ah, 9
int 21h
mov ah, 1
int 21h
sub al, 30h
mov bh, al
int 21h
sub al, 30h
mov bl, al

mov dx, offset msg2
mov ah, 9
int 21h
mov ah, 1
int 21h
sub al, 30h
mov ch, al
int 21h
sub al, 30h
mov cl, al

add bl, cl
add bh, ch

mov dx, offset res_msg
mov ah, 9
int 21h
mov dl, bh
add dl, 30h
mov ah, 2
int 21h

mov dl, bl
add dl, 30h
mov ah, 2
int 21h

ex:
mov ah, 4ch
int 21h
end
```

<a id="t12"></a>

## Task 12 — طرح رقمين وإظهار الفرق المطلق

**الصور 17–18**

> Subtract two 8-bit numbers: 1. With a positive result. 2. With a negative result.

في الصورة العنوان يتحدث عن الإشارتين، لكن رسالة الطباعة `Absolute Difference`. بعد `sub bl, cl` يتجاوز `jns` تعليمة `neg` عندما تكون النتيجة غير سالبة. لذلك يعطي `3 − 8` و`8 − 3` القيمة `5` في الحالتين.

```asm
dosseg
.model small
.data
msg1 db "Enter 1st num: $"
msg2 db 10, 13, "Enter 2nd num: $"
msg3 db 10, 13, "Absolute Difference = $"
.code
main:
mov ax, @data
mov ds, ax

mov dx, offset msg1
mov ah, 9
int 21h
mov ah, 1
int 21h
sub al, 30h
mov bl, al

mov dx, offset msg2
mov ah, 9
int 21h
mov ah, 1
int 21h
sub al, 30h
mov cl, al

sub bl, cl
jns print_res
neg bl

print_res:
mov dx, offset msg3
mov ah, 9
int 21h
mov dl, bl
add dl, 30h
mov ah, 2
int 21h

exit:
mov ah, 4ch
int 21h
end main
```

### إذا طلب إظهار الإشارة السالبة فعلًا

هذا بديل للجزء من `sub bl, cl` حتى ما قبل `exit:`. غيّر نص الرسالة الثالثة إلى `Difference = `. اطبع الرسالة قبل الطرح حتى يقفز `jns` اعتمادًا على أعلام الطرح.

```asm
mov dx, offset msg3
mov ah, 9
int 21h
sub bl, cl
jns print_res
neg bl
mov dl, "-"
mov ah, 2
int 21h

print_res:
mov dl, bl
add dl, 30h
mov ah, 2
int 21h
```

<a id="t13"></a>

## Task 13 — ضرب 8 بت و16 بت

**الصور 19–20**

> 8-bit Multiplication / 16-bit Multiplication.

عند `mul bl` توضع نتيجة `AL × BL` في `AX`. نسخة الصورة الأولى تعرض خانة واحدة، مثل `2 × 4 = 8`. لطباعة `9 × 9 = 81` استخدم روتين الطباعة العشرية. فُصلت التعليمات الموصولة بعلامة `|` في الصورة.

```asm
.model small
.data
m1 db "Num1: $"
m2 db 10, 13, "Num2: $"
res db 10, 13, "Product: $"
.code
main:
mov ax, @data
mov ds, ax

mov dx, offset m1
mov ah, 9
int 21h
mov ah, 1
int 21h
sub al, 30h
mov bl, al

mov dx, offset m2
mov ah, 9
int 21h
mov ah, 1
int 21h
sub al, 30h
mul bl
mov bl, al

mov dx, offset res
mov ah, 9
int 21h
mov dl, bl
add dl, 30h
mov ah, 2
int 21h

exit:
mov ah, 4ch
int 21h
end main
```

### 16-bit Multiplication

استخدم `dw` لقيم Word. النتيجة الكاملة بعد الضرب في `DX:AX`، الجزء الأعلى في `DX` والأدنى في `AX`. هنا `1234h × 0002h = 0000:2468h`.

```asm
.model small
.stack 100h
.data
num1 dw 1234h
num2 dw 0002h
.code
main:
mov ax, @data
mov ds, ax

mov ax, num1
mov bx, num2
mul bx

mov ah, 4ch
int 21h
end main
```

<a id="t14"></a>

## Task 14 — طباعة النص دون حروف العلة

**الصور 20–21**

> Write a program that takes an input string ("Cat is on the table") and prints it after removing all vowel letters (a, e, o, i, u).

البيانات في الصورة تبدأ بحرف `c` صغير، والنص جاهز في الذاكرة. المصفوفة `vowels` معرّفة، لكن الكود يقارن مباشرةً بالحروف الخمسة. `cat is on the table → ct s n th tbl`. إذا طُلب التعامل مع الأحرف الكبيرة أضف مقارناتها. أُكملت النهاية المقتطعة.

```asm
.model small
.data
str db 'cat is on the table$'
vowels db 'aeiou'
.code
main:
mov ax, @data
mov ds, ax

mov si, 0

next_char:
mov al, str[si]
cmp al, '$'
je end_prog

cmp al, 'a'
je is_vowel
cmp al, 'e'
je is_vowel
cmp al, 'i'
je is_vowel
cmp al, 'o'
je is_vowel
cmp al, 'u'
je is_vowel

mov dl, al
mov ah, 02h
int 21h

is_vowel:
inc si
jmp next_char

end_prog:
mov ah, 4ch
int 21h
end main
```

<a id="t15"></a>

## Task 15 — عكس النص بالمكدس

**الصور 22**

> Enter a string and print it in reverse.

المثال `ABC → CBA`. آخر حرف يدخل هو أول حرف يخرج. صفّر `AH` ثم ادفع `AX` كاملًا، وزد `CX` مرة لكل حرف. السطر `jcxz end_prog` مشطوب في صورة الدفتر، وأُبقي هنا لحماية حالة السطر الفارغ من `pop` بلا مقابل.

```asm
.model small
.stack 100h
.data
msg1 db 'Enter a string: $'
msg2 db 13, 10, 'Reversed string: $'
.code
main:
mov ax, @data
mov ds, ax

mov dx, offset msg1
mov ah, 09h
int 21h
mov cx, 0

input_loop:
mov ah, 01h
int 21h
cmp al, 13
je start_print
mov ah, 0
push ax
inc cx
jmp input_loop

start_print:
mov dx, offset msg2
mov ah, 09h
int 21h
jcxz end_prog

mov ah, 02h
print_loop:
pop dx
int 21h
loop print_loop

end_prog:
mov ah, 4ch
int 21h
end main
```

## Multi-digit — كيف تقرأ عددًا؟ | الصورة 23

`sum = sum * 10 + x`

`BL` يحمل القيمة المتراكمة، و`BH=10`، و`CL` يحمل الخانة الجديدة بعد طرح `30h`. انسخ `BH` إلى `AL` ونفّذ `mul bl` ثم أضف الخانة. لا حاجة لعكس المدخل.

| الخانة المقروءة | الحساب | القيمة الجديدة |
|---|---|---|
| 1 | 0 × 10 + 1 | 1 |
| 3 | 1 × 10 + 3 | 13 |
| 2 | 13 × 10 + 2 | 132 |

في الصورة يظهر أيضًا العدد 123. لهذا العدد يكون الترتيب 1 ثم 2 ثم 3، فتتدرج القيمة من 1 إلى 12 إلى 123. قالب `BL` يحتفظ بالبايت الأدنى فقط، لذا استخدمه لقيم من 0 إلى 255. كلمة Multi-digit وحدها لا تعني `.stack`.

<a id="t16"></a>

## Task 16 — مقارنة عدد متعدد الخانات مع 100

**الصور 23–24**

> Write an Assembly program to input a multi-digit number. If the number is greater than 100, print "great". If it is less than 100, print "less".

المطلوب طباعة رسالة فقط. لذلك لا يوجد `push/pop` ولا `.stack` في هذا الحل. `ja` يقفز للأكبر فقط، ولذلك يطبع مثال الصورة `less` عند 100 أيضًا. إذا حُددت حالة المساواة أضف `je` مستقلة مباشرةً بعد المقارنة.

```asm
dosseg
.model small
.data
msg1 db "enter numbers : ", 10, 13, "$"
msg2 db "Great", 10, 13, "$"
msg3 db "less", 10, 13, "$"
.code
main:
mov ax, @data
mov ds, ax

mov dx, offset msg1
mov ah, 9
int 21h
mov bl, 0
mov bh, 10

ag:
mov ah, 1
int 21h
cmp al, 13
je ex
sub al, 30h
mov cl, al
mov al, bh
mov ah, 0
mul bl
add cl, al
mov bl, cl
jmp ag

ex:
cmp bl, 100
ja great

mov dx, offset msg3
mov ah, 9
int 21h
jmp exprog

great:
mov dx, offset msg2
mov ah, 9
int 21h

exprog:
mov ah, 4ch
int 21h
end
```

## Divide & Stack — طباعة عدد متعدد الخانات | الصور 25–26

في `div cl` مثلًا، إذا كانت `AX=5` و`CL=2` فالخارج `AL=2` والباقي `AH=1`. عند الطباعة نقسم على 10، وندفع `AX` بعد كل قسمة لأن `AH` يحمل الخانة المطلوبة.

| المقسوم | الخارج AL | الباقي AH | ما يوضع على المكدس |
|---|---|---|---|
| 132 | 13 | 2 | `AH=2, AL=13` |
| 13 | 1 | 3 | `AH=3, AL=1` |
| 1 | 0 | 1 | `AH=1, AL=0` |

نضع علامة أسفل القيم أولًا. نسترجع البواقي بترتيب 1 ثم 3 ثم 2 ونضيف `30h` لكل منها. النتيجة `132`. حتى عندما يكون المدخل صفرًا، يجب إجراء قسمة واحدة لطباعة `0`. العلامة في النسخ التالية هي `!`، ويمكن استخدام علامة أخرى خارج مجال البواقي بشرط تطابق الدفع والفحص.

```asm
dosseg
.model small
.stack 100
.data
msg1 db "enter numbers : ", 10, 13, "$"
.code
main:
mov ax, @data
mov ds, ax

mov dx, offset msg1
mov ah, 9
int 21h
mov bl, 0
mov bh, 10

ag:
mov ah, 1
int 21h
cmp al, 13
je L1
sub al, 30h
mov cl, al
mov al, bh
mov ah, 0
mul bl
add cl, al
mov bl, cl
jmp ag

L1:
mov ah, "!"
mov al, "!"
push ax
mov ah, 0
mov al, bl

next:
div bh
push ax
cmp al, 0
jz pt
mov ah, 0
jmp next

pt:
pop ax
cmp ah, "!"
jz ex
mov dl, ah
add dl, 30h
mov ah, 2
int 21h
jmp pt

ex:
mov ah, 4ch
int 21h
end
```

<a id="t17"></a>

## Task 17 — جمع عددين متعددي الخانات

**الصور 27–30**

> Write a program that sum two multi-digit numbers.

مثال الشاشة `125 + 100 = 225`. المكدس هنا للطباعة. صفّر `BL` قبل قراءة العدد الثاني. في هذا القالب كل من العددين والمجموع في حدود 255، وإلا يضيع الحمل عند الجمع في `AL`. راجع ملحق التوسعة عند احتمال مجموع أكبر.

### الطريقة الأولى — تكرار كود القراءة داخل main

```asm
dosseg
.model small
.stack 100
.data
msg1 db "enter number 1 : ", 10, 13, "$"
msg2 db "enter number 2 : ", 10, 13, "$"
num1 db ?
num2 db ?
.code
main:
mov ax, @data
mov ds, ax

mov dx, offset msg1
mov ah, 9
int 21h
mov bl, 0
mov bh, 10

rd1:
mov ah, 1
int 21h
cmp al, 13
je L1
sub al, 30h
mov cl, al
mov al, bh
mov ah, 0
mul bl
add cl, al
mov bl, cl
jmp rd1

L1:
mov num1, bl

mov dx, offset msg2
mov ah, 9
int 21h
mov bl, 0
mov bh, 10

rd2:
mov ah, 1
int 21h
cmp al, 13
je L2
sub al, 30h
mov cl, al
mov al, bh
mov ah, 0
mul bl
add cl, al
mov bl, cl
jmp rd2

L2:
mov num2, bl

mov al, num1
add al, num2
mov bl, al

mov ah, "!"
mov al, "!"
push ax
mov ah, 0
mov al, bl

next:
div bh
push ax
cmp al, 0
jz pt
mov ah, 0
jmp next

pt:
pop ax
cmp ah, "!"
jz ex
mov dl, ah
add dl, 30h
mov ah, 2
int 21h
jmp pt

ex:
mov ah, 4ch
int 21h
end
```

### الطريقة الثانية — CALL وRET

عند تكرار القراءة، اكتب `Rdnum` مرة واحدة. تستقبل `Pntnum` الرقم في `BL` وتفترض أن `BH=10` كما تركته `Rdnum`. القراءة تغيّر `AX/BL/BH/CL` والطباعة تغيّر `AX/DL`. في الصورة 30 تقفز الطباعة إلى الخروج مباشرةً ويظهر `ret` بعد قفزة غير مشروطة. هنا فُصل `ex: ret` عن `xt:` كما في الصورة 32، حتى تعود كل دعوة إلى السطر التالي لها.

```asm
dosseg
.model small
.stack 100
.data
msg1 db "enter number 1 : ", 10, 13, "$"
msg2 db "enter number 2 : ", 10, 13, "$"
num1 db ?
num2 db ?
.code
main:
mov ax, @data
mov ds, ax

mov dx, offset msg1
mov ah, 9
int 21h
call Rdnum
mov num1, bl

mov dx, offset msg2
mov ah, 9
int 21h
call Rdnum
mov num2, bl

mov al, num1
add al, num2
mov bl, al
call Pntnum
jmp xt

Rdnum:
mov bl, 0
mov bh, 10

rd1:
mov ah, 1
int 21h
cmp al, 13
je L1
sub al, 30h
mov cl, al
mov al, bh
mov ah, 0
mul bl
add cl, al
mov bl, cl
jmp rd1

L1:
ret

Pntnum:
mov ah, "!"
mov al, "!"
push ax
mov ah, 0
mov al, bl

next:
div bh
push ax
cmp al, 0
jz pt
mov ah, 0
jmp next

pt:
pop ax
cmp ah, "!"
jz ex
mov dl, ah
add dl, 30h
mov ah, 2
int 21h
jmp pt

ex:
ret

xt:
mov ah, 4ch
int 21h
end
```

<a id="t18"></a>

## Task 18 — خارج القسمة والباقي

**الصور 30–32**

> Allow entry of two numbers A and B. Print the result of A / B and the remainder.

الصورة 30 تعرض السؤال على اللوح. في الحل تُحفظ نتيجتا `div ch` في `res` و`rem` قبل أي طباعة. `175 ÷ 23 = 7` والباقي `14`. المثال يفترض أن المقسوم عليه ليس صفرًا. في سؤال جديد يسمح بالصفر افحص `CH` قبل `div ch` واقفز إلى معالجة مستقلة.

```asm
.model small
.stack 100
.data
msg1 db "enter number 1 : ", 10, 13, "$"
msg2 db "enter number 2 : ", 10, 13, "$"
msg3 db "result= ", 10, 13, "$"
msg4 db "rem= $"
num1 db ?
num2 db ?
res db ?
rem db ?
.code
main:
mov ax, @data
mov ds, ax

mov dx, offset msg1
mov ah, 9
int 21h
call Rdnum
mov num1, bl

mov dx, offset msg2
mov ah, 9
int 21h
call Rdnum
mov num2, bl

mov ah, 0
mov al, num1
mov ch, num2
div ch
mov res, al
mov rem, ah

mov dx, offset msg3
mov ah, 9
int 21h
mov bl, res
call Pntnum

mov dx, offset msg4
mov ah, 9
int 21h
mov bl, rem
call Pntnum
jmp xt

Rdnum:
mov bl, 0
mov bh, 10

rd1:
mov ah, 1
int 21h
cmp al, 13
je L1
sub al, 30h
mov cl, al
mov al, bh
mov ah, 0
mul bl
add cl, al
mov bl, cl
jmp rd1

L1:
ret

Pntnum:
mov ah, "!"
mov al, "!"
push ax
mov ah, 0
mov al, bl

next:
div bh
push ax
cmp al, 0
jz pt
mov ah, 0
jmp next

pt:
pop ax
cmp ah, "!"
jz ex
mov dl, ah
add dl, 30h
mov ah, 2
int 21h
jmp pt

ex:
ret

xt:
mov ah, 4ch
int 21h
end
```

<a id="t19"></a>

## Task 19 — طباعة القواسم تنازليًا

**الصور 33**

> Allow entry of a number (<255). Print the divisors of the number.

المسألة على اللوح بين 18 و20. أدخل عددًا موجبًا. ثبّت الأصل في `CL` وقلّل المقسوم عليه في `num`. اطبعه إذا كان الباقي صفرًا. `18 → 18 9 6 3 2 1`. عبارة «وباقي الكود نفس يلي قبل» تعني ضم روتيني السؤال السابق. أُضيف فحص للصفر قبل الحلقة لتجنب قسمة غير صالحة. الرسالة `msg2` معرّفة كما في الصورة دون استخدامها.

```asm
dosseg
.model small
.stack 100
.data
msg1 db "enter a number : ", 10, 13, "$"
msg2 db "divisor= ", 10, 13, "$"
num db ?
.code
main:
mov ax, @data
mov ds, ax

mov dx, offset msg1
mov ah, 9
int 21h
call Rdnum
mov num, bl
mov al, num
mov cl, num
cmp cl, 0
je xt

ag:
mov ah, 0
mov al, cl
div num
cmp ah, 0
jnz nxt
mov bl, num
call Pntnum
mov dl, " "
mov ah, 2
int 21h

nxt:
sub num, 1
jnz ag
jmp xt

Rdnum:
mov bl, 0
mov bh, 10

rd1:
mov ah, 1
int 21h
cmp al, 13
je L1
sub al, 30h
mov cl, al
mov al, bh
mov ah, 0
mul bl
add cl, al
mov bl, cl
jmp rd1

L1:
ret

Pntnum:
mov ah, "!"
mov al, "!"
push ax
mov ah, 0
mov al, bl

next:
div bh
push ax
cmp al, 0
jz pt
mov ah, 0
jmp next

pt:
pop ax
cmp ah, "!"
jz ex
mov dl, ah
add dl, 30h
mov ah, 2
int 21h
jmp pt

ex:
ret

xt:
mov ah, 4ch
int 21h
end
```

## Drawing — تجهيز الشاشة والرسم والاستعادة | الصورة 34

| العنصر | ما تستخدمه في الكود |
|---|---|
| حفظ الوضع الحالي | `AH=0Fh` ثم `int 10h`، وبعدها `push ax` لحفظ الوضع الموجود في `AL` |
| وضع الرسم | `AH=00h` مع `AL=12h` ثم `int 10h`، بدقة 640 × 480 |
| نقطة | `AH=0Ch` و`AL` للون. `0C01h` أزرق، `0C02h` أخضر، `0C04h` أحمر، `0C0Fh` أبيض |
| الإحداثيات | `CX` للعمود من 0 إلى 639، `DX` للسطر من 0 إلى 479. الأصل أعلى اليسار، والوسط المستخدم `(320,240)` |
| الاتجاه | يمين `inc cx`، يسار `dec cx`، أعلى `dec dx`، أسفل `inc dx` |
| أفقي / عمودي | ثبّت `DX` وغيّر `CX` / ثبّت `CX` وغيّر `DX` |
| مستطيل ممتلئ | ارسم كل أعمدة السطر، ثم زد `DX` وأعد `CX` لبداية السطر |
| معادلة رياضية | للنقطة الرياضية `(x,y)` ارسم عند `CX=320+x` و`DX=240-y` عندما تكون نقطة الأصل وسط الشاشة |

**بداية الرسم**

```asm
mov ah, 0Fh
int 10h
push ax
mov ah, 00h
mov al, 12h
int 10h
```

**بعد الرسم** — انتظر ضغطة دون إظهارها، ثم استعد وضع الشاشة قبل الخروج. يجب أن تكون كل عمليات الدفع الأخرى قد استُرجعت أولًا.

```asm
mov ah, 07h
int 21h
pop ax
mov ah, 00h
int 10h
```

<a id="t20"></a>

## Task 20 — نقطة خضراء في الوسط

**الصور 35**

> Write a program to draw a green pixel at the center of screen.

نقطة واحدة عند `(320,240)`. لا تحتاج حلقة. يستخدم المكدس هنا لحفظ وضع الشاشة. في وضع 12h تُستخدم الصفحة 0. عند الحاجة إلى ضبط الصفحة صراحةً ضع `mov bh, 0` قبل رسم النقاط.

```asm
dosseg
.model small
.stack 100
.data
.code
main:
mov ax, @data
mov ds, ax

mov ah, 0Fh
int 10h
push ax
mov ah, 00h
mov al, 12h
int 10h

mov ax, 0C02h
mov cx, 320
mov dx, 240
int 10h

mov ah, 07h
int 21h
pop ax
mov ah, 00h
int 10h

xt:
mov ah, 4ch
int 21h
end
```

<a id="t21"></a>

## Task 21 — خط أفقي

**الصور 36–37**

> Write a program that draw a horizontal line from x = 161 to x = 360 at the center of the screen.

الصورة 36 تكتب 161 في السؤال، لكن الكود والرسم يبدآن من 160. الكود التالي يعكس الرسم، ويشمل 360 باستخدام `jbe`. عند حل نص السؤال حرفيًا ابدأ بـ`mov cx, 161`. ثبّت `DX=240`.

```asm
dosseg
.model small
.stack 100
.data
.code
main:
mov ax, @data
mov ds, ax

mov ah, 0Fh
int 10h
push ax
mov ah, 00h
mov al, 12h
int 10h

mov ax, 0C02h
mov dx, 240
mov cx, 160

ag:
int 10h
inc cx
cmp cx, 360
jbe ag

mov ah, 07h
int 21h
pop ax
mov ah, 00h
int 10h

xt:
mov ah, 4ch
int 21h
end
```

### نسخة Subroutine من الصورة 37

يفيد `pntpix` عند تكرار رسم النقاط. لاحظ أن `jnz ag` هنا ينهي التكرار عند وصول العداد إلى 360، فتكون آخر نقطة 359. إذا كان الطرف الأخير مطلوبًا أيضًا، استعمل `jbe ag` بعد المقارنة.

```asm
dosseg
.model small
.stack 100
.data
.code
main:
mov ax, @data
mov ds, ax

mov ah, 0Fh
int 10h
push ax
mov ah, 00h
mov al, 12h
int 10h

mov dx, 240
mov cx, 160

ag:
call pntpix
inc cx
cmp cx, 360
jnz ag
jmp xt

pntpix:
mov ax, 0C02h
int 10h
ret

xt:
mov ah, 07h
int 21h
pop ax
mov ah, 00h
int 10h

mov ah, 4ch
int 21h
end
```

<a id="t22"></a>

## Task 22 — مستطيل ممتلئ بلونين

**الصور 37–38**

> Write a program that draws the following shape.

الشكل مستطيل من `x=150` إلى `450` ومن `y=150` إلى `250`. على كل سطر ارسم الأعمدة 150–300 بالأحمر، ثم 301–450 بالأخضر، ثم انتقل لسطر جديد. لا تعِد `CX` إلى 150 إلا عند بداية سطر جديد.

```asm
dosseg
.model small
.stack 100
.data
.code
main:
mov ax, @data
mov ds, ax

mov ah, 0Fh
int 10h
push ax
mov ah, 00h
mov al, 12h
int 10h

mov dx, 150

draw_dx:
mov cx, 150

red_ag:
call pntred
inc cx
cmp cx, 300
jbe red_ag

green_ag:
call pntgreen
inc cx
cmp cx, 450
jbe green_ag

inc dx
cmp dx, 250
jbe draw_dx
jmp xt

pntgreen:
mov ax, 0C02h
int 10h
ret

pntred:
mov ax, 0C04h
int 10h
ret

xt:
mov ah, 07h
int 21h
pop ax
mov ah, 00h
int 10h

mov ah, 4ch
int 21h
end
```

<a id="t23"></a>

## Task 23 — تحريك نقطة خضراء مع ترك أثر

**الصور 39–40**

> Write an Assembly program that uses the W, A, S, D keys to move a green pixel on the screen, leaving a continuous line behind it.

ابدأ من الوسط. ارسم، ثم اقرأ المفتاح دون إظهاره، ثم غيّر إحداثيًا واحدًا. لا تمسح النقطة السابقة. يقبل المثال الأحرف الصغيرة والكبيرة. `W` أعلى، `S` أسفل، `A` يسار، `D` يمين. لا توجد حدود للحركة في الصورة. Enter ينقل إلى `xt`، وهناك قراءة إضافية قبل استعادة الشاشة. إذا طُلب خروج فوري عند Enter، احذف القراءة الإضافية فقط.

```asm
dosseg
.model small
.stack 100
.data
.code
main:
mov ax, @data
mov ds, ax

mov ah, 0Fh
int 10h
push ax
mov ah, 00h
mov al, 12h
int 10h

mov dx, 240
mov cx, 320

game_loop:
mov ax, 0C02h
int 10h
mov ah, 07h
int 21h

cmp al, 'w'
je move_up
cmp al, 'W'
je move_up

cmp al, 's'
je move_down
cmp al, 'S'
je move_down

cmp al, 'a'
je move_left
cmp al, 'A'
je move_left

cmp al, 'd'
je move_right
cmp al, 'D'
je move_right

cmp al, 13
je xt
jmp game_loop

move_up:
dec dx
jmp game_loop

move_down:
inc dx
jmp game_loop

move_left:
dec cx
jmp game_loop

move_right:
inc cx
jmp game_loop

xt:
mov ah, 07h
int 21h
pop ax
mov ah, 00h
int 10h

mov ah, 4ch
int 21h
end
```

<a id="t24"></a>

## Task 24 — محوران وخطان بميلين مختلفين

**الصور 41–42**

> Write a program that draws the following shape.

المحوران أبيضان ويتقاطعان عند `(320,240)`. الخط الأخضر `y=x` بزاوية 45° يصل إلى `(420,140)`. الخط الأزرق `y=2x` يصل إلى `(420,40)`. زِد العمود مرة، وأنقص السطر مرة للأخضر ومرتين للأزرق. أعد الإحداثيات للوسط قبل الخط الثاني.

**حدود الصورة في 24 و25** — نُقلت المقارنتان `640` و`480` مع `jbe` كما في الورقة. هذا يحاول رسم نقطة خارج كل محور. عند توليد حل جديد استخدم `jb` مع 640 و480 أو `jbe` مع 639 و479.

```asm
dosseg
.model small
.stack 100
.data
.code
main:
mov ax, @data
mov ds, ax

mov ah, 0Fh
int 10h
push ax
mov ah, 00h
mov al, 12h
int 10h

mov cx, 0
mov dx, 240

x_axis:
mov ax, 0C0Fh
int 10h
inc cx
cmp cx, 640
jbe x_axis

mov dx, 0
mov cx, 320

y_axis:
mov ax, 0C0Fh
int 10h
inc dx
cmp dx, 480
jbe y_axis

mov dx, 240
mov cx, 320

green_line:
mov ax, 0C02h
int 10h
inc cx
dec dx
cmp cx, 420
jbe green_line

mov cx, 320
mov dx, 240

blue_line:
mov ax, 0C01h
int 10h
inc cx
sub dx, 2
cmp cx, 420
jbe blue_line

xt:
mov ah, 07h
int 21h
pop ax
mov ah, 00h
int 10h

mov ah, 4ch
int 21h
end
```

<a id="t25"></a>

## Task 25 — رسم الدالة y = x² + 2 باستخدام روتين

**الصور 42–44**

> Write a subroutine that finds Y = X^2 + 2 and plot Y.

تتدرج `current_x` من 0 إلى 15 شاملًا. يعيد `find_y` النتيجة في `AX`. اطرحها من 240 قبل إعادة استخدام `AX` للون. أول نقطة `(320,238)` وآخر نقطة `(335,13)`. في الورقة المنحنى المرسوم يدويًا أحمر والكود أزرق. نُقل لون الكود، وبديله للأحمر `0C04h`. يرسم البرنامج 16 نقطة دون وصل بينها. `mov ah, 0` بعد العودة صالح لهذا المدى فقط لأن 227 أقل من 256.

```asm
dosseg
.model small
.stack 100
.data
current_x dw 0
.code
main:
mov ax, @data
mov ds, ax

mov ah, 0Fh
int 10h
push ax
mov ah, 00h
mov al, 12h
int 10h

mov cx, 0
mov dx, 240

x_axis:
mov ax, 0C0Fh
int 10h
inc cx
cmp cx, 640
jbe x_axis

mov dx, 0
mov cx, 320

y_axis:
mov ax, 0C0Fh
int 10h
inc dx
cmp dx, 480
jbe y_axis

Loop_1:
mov ax, current_x
call find_y
mov cx, 320
add cx, current_x
mov dx, 240
mov ah, 0
sub dx, ax
mov ax, 0C01h
int 10h

inc current_x
cmp current_x, 15
jbe Loop_1
jmp xt

find_y:
mov bl, al
mul bl
add ax, 2
ret

xt:
mov ah, 07h
int 21h
pop ax
mov ah, 00h
int 10h

mov ah, 4ch
int 21h
end
```

## ملحق للموديل — عند تغيير شروط السؤال فقط

هذا الملحق إضافة تطبيقية منفصلة عن أمثلة الصور. لا تضفه تلقائيًا إلى حل بسيط.

| السؤال الجديد | القرار |
|---|---|
| أدخل عددًا حتى 255 واطبع كلمة Even أو Odd | اقرأ مثل 16، ثم افحص الزوجية واطبع نصًا. لا يلزم مكدس للطباعة النصية |
| أدخل حرفًا وكرّره 12 مرة | اقرأ عدد التكرار مثل 16، لا تطبعه كعدد. احفظ الحرف في الذاكرة قبل استخدام `BL` لتجميع العدد |
| أدخل رقمين منفردين واطبع مجموعهما مهما كان | القراءة مثل 10، أما الطباعة فتستدعي `Pntnum` مع `BH=10` لأن المجموع قد يصل إلى 18 |
| احسب عدد مرات حرف في نص طويل | عدّ مثل 8، ثم انقل `CL` إلى `BL` واضبط `BH=10` واستدعِ `Pntnum`. لا تضف `30h` قبل الاستدعاء |
| أدخل 20 عددًا واجمعها | استخدم `Rdnum` داخل حلقة، وخزّن العدّاد في الذاكرة أو احفظ `CX` لأن القراءة تستخدم `CL`. اجمع في Word إن كان المجموع قد يتجاوز 255 |
| أدخل 200 و100 واطبع 300 | اجمع في `AX` بعد التوسيع، ثم استخدم `PntWord` أدناه لأن مجموع البايتين لا يتسع في `BL` |
| ارسم خطًا عموديًا | عدّل 21 بتثبيت `CX` وتغيير `DX`. أعد وضع الشاشة مرة واحدة في النهاية |
| ارسم نقطة تتحرك دون أثر | قبل تغيير الإحداثيات أعد رسم الموضع القديم بلون الخلفية. احفظ المفتاح إذا احتجت `AL` بعد تغيير اللون |

### مثال إضافي مستقل — مجموع عددين من 0 إلى 255 عندما يتجاوز الناتج 255

يُقرأ كل مدخل بالطريقة الأصلية ويُجمعان بعد التوسيع إلى 16 بت. يقبل `PntWord` قيمة غير موقعة في `AX` من 0 إلى 65535. يقسم على `BX=10` بعد تصفير `DX`، ويدفع الباقي في `DX` ويستخدم `CX` للعدّ. إذا تجاوز **المدخل نفسه** 255 فاستخدم قارئ Word بدل `Rdnum`.

```asm
dosseg
.model small
.stack 100h
.data
msg1 db "enter number 1 : ", 10, 13, "$"
msg2 db "enter number 2 : ", 10, 13, "$"
num1 db ?
num2 db ?
.code
main:
mov ax, @data
mov ds, ax

mov dx, offset msg1
mov ah, 9
int 21h
call Rdnum
mov num1, bl

mov dx, offset msg2
mov ah, 9
int 21h
call Rdnum
mov num2, bl

mov ah, 0
mov al, num1
mov dh, 0
mov dl, num2
add ax, dx
call PntWord
jmp xt

Rdnum:
mov bl, 0
mov bh, 10

rd1:
mov ah, 1
int 21h
cmp al, 13
je L1
sub al, 30h
mov cl, al
mov al, bh
mov ah, 0
mul bl
add cl, al
mov bl, cl
jmp rd1

L1:
ret

PntWord:
mov bx, 10
mov cx, 0

divide_word:
mov dx, 0
div bx
push dx
inc cx
cmp ax, 0
jnz divide_word

print_word:
pop dx
add dl, 30h
mov ah, 2
int 21h
loop print_word
ret

xt:
mov ah, 4ch
int 21h
end
```

### روتين بديل لقراءة عدد غير موقّع من 0 إلى 65535

يفترض أن المدخل أرقام عشرية وأن القيمة ضمن المدى. ضع `.stack 100h` مع `call RdWord` وخزّن الناتج في متغير `dw` من `AX`. لا تستخدم هذا الروتين تلقائيًا إذا كان المطلوب مثال المقارنة البسيط في 16. يغيّر `AX/BX/CX/DX`.

```asm
RdWord:
mov bx, 0

read_word:
mov ah, 1
int 21h
cmp al, 13
je word_done
sub al, 30h
mov cl, al
mov ch, 0
mov ax, bx
mov bx, 10
mul bx
add ax, cx
mov bx, ax
jmp read_word

word_done:
mov ax, bx
ret
```

**قاعدة الإخراج الأخيرة** — عند تلقي مسألة، اختر أقرب كتلة وعدّلها بما يلزم للمطلوب. أعد كود Assembly كاملًا وحده وبدون تعليقات. لا تلحق به نص هذا المرجع أو أرقام الصور أو ملاحظات المراجعة.
