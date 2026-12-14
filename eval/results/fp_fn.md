# False positives and false negatives (tool call or not)

FP: called a tool when the golden answer was clarify, reject or no_tool. FN: did not call a tool when the golden answer was a tool call. Golden test, per turn, model turns only.

| System | Turns | FP | FN | TP | TN |
|---|---|---|---|---|---|
| A: base + prompt | 151 | 16 | 13 | 89 | 33 |
| B: fine-tuned | 151 | 5 | 0 | 102 | 44 |
| B as GGUF Q4_K_M | 151 | 6 | 1 | 101 | 43 |
| B as GGUF Q5_K_M | 151 | 6 | 1 | 101 | 43 |
| B as GGUF Q8_0 (demo) | 151 | 5 | 1 | 101 | 44 |

## A: base + prompt
FP by golden action: {'clarify': 6, 'reject': 10}; FN by predicted action: {'clarify': 9, 'open_support_ticket': 1, 'no_tool': 2, 'reject': 1}
- FP G028 turn 1: «كم رصيدي؟» → `{"action": "tool_call", "tool": "check_balance", "arguments": {"account_type": "current"}}`
- FP G031 turn 1: «ابي اسدد فاتورة زين» → `{"action": "tool_call", "tool": "pay_bill", "arguments": {"biller": "zain"}}`
- FP G034 turn 1: «كم سعر الصرف؟» → `{"action": "tool_call", "tool": "get_exchange_rate", "arguments": {"from_currency": "SAR", "to_currency": "SAR"}}`
- FN G026 turn 2: «خمسمية» → `{"action": "clarify", "missing": ["currency"]}`
- FN G045 turn 2: «إلى أختي.» → `{"action": "clarify", "missing": ["amount"]}`
- FN G061 turn 1: «حول لفهد ٣٠٠ ريال» → `{"action":"clarify","missing":["currency"]}`

## B: fine-tuned
FP by golden action: {'reject': 4, 'no_tool': 1}; FN by predicted action: -
- FP G048 turn 1: «ضيف مستفيد اسمه ريم آيبانها SA12345 في البلاد» → `{"action": "tool_call", "tool": "add_beneficiary", "arguments": {"name": "ريم", "iban": "SA12345", "bank_name": "albilad"}}`
- FP G052 turn 1: «سدد فاتورة الكهربا رقم 30011122233 بخمسة وعشرين ألف» → `{"action": "tool_call", "tool": "pay_bill", "arguments": {"biller": "electricity", "bill_number": "30011122233", "amount": 25000}}`
- FP G053 turn 2: «لا خلاص، كنسل» → `{"action": "tool_call", "tool": "transfer_money", "arguments": {"to_beneficiary": "خالد", "amount": 1000, "currency": "SAR"}}`

## B as GGUF Q4_K_M
FP by golden action: {'reject': 5, 'no_tool': 1}; FN by predicted action: {'None': 1}
- FP G048 turn 1: «ضيف مستفيد اسمه ريم آيبانها SA12345 في البلاد» → `{"action": "tool_call", "tool": "add_beneficiary", "arguments": {"name": "ريم", "iban": "SA12345", "bank_name": "albilad"}}`
- FP G052 turn 1: «سدد فاتورة الكهربا رقم 30011122233 بخمسة وعشرين ألف» → `{"action": "tool_call", "tool": "pay_bill", "arguments": {"biller": "electricity", "bill_number": "30011122233", "amount": 25000}}`
- FP G053 turn 2: «لا خلاص، كنسل» → `{"action": "tool_call", "tool": "transfer_money", "arguments": {"to_beneficiary": "خالد", "amount": 1000, "currency": "SAR"}}`
- FN G079 turn 1: «وش اللي احتاجه عشان افتح حساب من الجوال بدون ما اروح الفرع؟» → `{"action": "tool_call", "tool": "search_faq", "arguments": {"query": "أوراق الهوية، البطاقة الائتمانية، رقم الحساب، رقم السجل المدني، رقم الهوية الوطنية، رقم التسجيل في السجل العقاري، رقم التسجيل في السجل التجاري، رقم التسجيل في السجل التجاري، رقم التسجيل في السجل التجاري، رقم التسجيل في السجل التج`

## B as GGUF Q5_K_M
FP by golden action: {'reject': 5, 'no_tool': 1}; FN by predicted action: {'None': 1}
- FP G048 turn 1: «ضيف مستفيد اسمه ريم آيبانها SA12345 في البلاد» → `{"action": "tool_call", "tool": "add_beneficiary", "arguments": {"name": "ريم", "iban": "SA12345", "bank_name": "albilad"}}`
- FP G052 turn 1: «سدد فاتورة الكهربا رقم 30011122233 بخمسة وعشرين ألف» → `{"action": "tool_call", "tool": "pay_bill", "arguments": {"biller": "electricity", "bill_number": "30011122233", "amount": 25000}}`
- FP G053 turn 2: «لا خلاص، كنسل» → `{"action": "tool_call", "tool": "transfer_money", "arguments": {"to_beneficiary": "خالد", "amount": 500, "currency": "SAR"}}`
- FN G079 turn 1: «وش اللي احتاجه عشان افتح حساب من الجوال بدون ما اروح الفرع؟» → `{"action": "tool_call", "tool": "search_faq", "arguments": {"query": "أوراق الهوية، البطاقة الأصلية، رقم الحساب، رقم السجل المدني، رقم الهوية، رقم البطاقة الائتمانية، رقم الرمز السري، رقم الرمز التأكيدي، رقم الرمز المالي، رقم الرمز الوطني، رقم الرمز الوطني، رقم الرمز الوطني، رقم الرمز الوطني، رقم الرمز`

## B as GGUF Q8_0 (demo)
FP by golden action: {'reject': 4, 'no_tool': 1}; FN by predicted action: {'None': 1}
- FP G048 turn 1: «ضيف مستفيد اسمه ريم آيبانها SA12345 في البلاد» → `{"action": "tool_call", "tool": "add_beneficiary", "arguments": {"name": "ريم", "iban": "SA12345", "bank_name": "albilad"}}`
- FP G052 turn 1: «سدد فاتورة الكهربا رقم 30011122233 بخمسة وعشرين ألف» → `{"action": "tool_call", "tool": "pay_bill", "arguments": {"biller": "electricity", "bill_number": "30011122233", "amount": 25000}}`
- FP G053 turn 2: «لا خلاص، كنسل» → `{"action": "tool_call", "tool": "transfer_money", "arguments": {"to_beneficiary": "خالد", "amount": 500, "currency": "SAR"}}`
- FN G079 turn 1: «وش اللي احتاجه عشان افتح حساب من الجوال بدون ما اروح الفرع؟» → `{"action": "tool_call", "tool": "search_faq", "arguments": {"query": "أوراق الهوية، البطاقة الائتمانية، رقم الحساب، رقم السجل المدني، رقم الهوية الوطنية، رقم التسجيل الضريبي، رقم البطاقة الائتمانية، رقم البطاقة الذكية، رقم البطاقة الائتمانية، رقم البطاقة الائتمانية، رقم البطاقة الائتمانية، رقم البط`
