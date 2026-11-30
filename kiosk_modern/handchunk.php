<?php
require("design.php");
TOP();
?>
<h1>ЗНАКОМСТВО С РОБОТОМ</h1>
<link rel="stylesheet" href="virtualkeyboard/styles.css?v=modern4" type="text/css">
<script src='virtualkeyboard/virtualkeyboard.js?1'></script>

<div style='text-align:center;font-size:24px;color:#291852;margin-bottom:16px;'>Хотите, чтобы робот Вас узнавал?</div>

<div style='width:100%;text-align:center;'>
	<table class=namePanel cellpadding=2 cellspacing=0>
		<tr>
			<td class=namePanel>Как мне Вас называть? Введите имя:</td>
		</tr>
		<tr>
			<td style='padding-left:48px;padding-right:48px'>
				<table width=100% height=40 class=searchString cellspacing=0 cellpadding=0>
					<tr>
						<td width=99% id=nameEdit class=searchString onclick='SetVirtualKeyboardFocus("nameEdit",32)'><font color=gray>Ваше имя</font></td>
					</tr>
				</table>
			</td>
		</tr>
		<tr>
			<td align=center>
				<table align=center height=40 cellspacing=12>
					<tr>
						<td class=sendButton
							onmousedown='this.className="sendButtonDown"'
							ontouchstart='this.className="sendButtonDown"'
							onmouseout='this.className="sendButton"'
							ontouchend='this.className="sendButton"'
							ontouchcancel='this.className="sendButton"'
							onmouseup='this.className="sendButton"'
							onclick='location="index.php"'
							>Отмена</td>
  						<td class=sendButton
  							onmousedown='this.className="sendButtonDown"'
  							ontouchstart='this.className="sendButtonDown"'
  							onmouseout='this.className="sendButton"'
  							ontouchend='this.className="sendButton"'
							ontouchcancel='this.className="sendButton"'
							onmouseup='this.className="sendButton"'
  							onclick='DoEnter()'>Далее»</td>
					</tr>
				</table>
			</td>
		</tr>
	</table>
<script>
	VirtualKeyboard();
	SetVirtualKeyboardFocus('nameEdit',32);
	<?php
		if (isset($_GET['name']))
		{
			print "	SetVirtualInputText(\"nameEdit\",\""._html_($_GET['name'])."\");\n";
		}
	?>
</script>
</div>

<script>
var MASHA_FOLD_MAP = {"a": "а", "b": "в", "c": "с", "d": "д", "e": "е", "f": "ф", "g": "г", "h": "н", "i": "и", "j": "ж", "k": "к", "l": "л", "m": "м", "n": "н", "o": "о", "p": "р", "r": "р", "s": "с", "t": "т", "u": "у", "v": "в", "w": "в", "x": "х", "y": "у", "z": "з", "0": "о", "1": "и", "3": "е", "4": "ч", "6": "б"};
var MASHA_PHON_MULTI = [["shch", "щ"], ["sch", "щ"], ["zh", "ж"], ["ch", "ч"], ["sh", "ш"], ["kh", "х"], ["ts", "ц"], ["tz", "ц"], ["yu", "ю"], ["ju", "ю"], ["ya", "я"], ["ja", "я"], ["yo", "е"], ["jo", "е"], ["ye", "е"], ["je", "е"]];
var MASHA_PHON_SINGLE = {"a": "а", "b": "б", "v": "в", "w": "в", "g": "г", "d": "д", "e": "е", "z": "з", "i": "и", "j": "й", "k": "к", "l": "л", "m": "м", "n": "н", "o": "о", "p": "п", "r": "р", "s": "с", "t": "т", "u": "у", "f": "ф", "h": "х", "q": "к"};
var MASHA_BAD_SUB = ["ахуе", "бляд", "блят", "блять", "вагин", "владыка", "властелин", "всемогущ", "выеб", "выср", "гандон", "гитлер", "гнид", "говн", "гомик", "гомосек", "гондон", "господин", "госпожа", "дебил", "дерьм", "доеб", "долбаеб", "долбан", "долбоеб", "дроч", "дьявол", "ебал", "ебана", "ебанат", "ебаны", "ебат", "ебис", "еблан", "ебло", "ебну", "ебт", "ебут", "ебуч", "ебыр", "жопа", "жопк", "жопн", "жопо", "жопу", "заеб", "залуп", "заср", "идиот", "император", "клитор", "кретин", "лошар", "маньяк", "минет", "мраз", "мудаеб", "мудак", "мудил", "мудоеб", "наеб", "нахера", "нахрен", "наху", "нацист", "нигер", "обеб", "обоср", "объеб", "отеб", "отсос", "отъеб", "охуе", "паскуд", "педерас", "педик", "пенис", "перд", "переб", "петуш", "пидар", "пидарас", "пидерас", "пидор", "пидорас", "пидр", "пизд", "повелит", "повелител", "подонк", "подонок", "поеб", "порн", "похер", "похрен", "поху", "приеб", "прислуг", "проеб", "проср", "проститут", "рабовладел", "разеб", "разъеб", "сатан", "сволоч", "сиски", "сиськ", "сиська", "сперм", "срака", "сраная", "сраны", "срань", "срать", "сучар", "сучк", "съеб", "сьеб", "терорист", "титьк", "трахае", "трахал", "трахат", "трахаю", "трахн", "убийц", "ублюд", "уеб", "фашист", "херня", "херов", "хозяин", "хозяйк", "хозяйн", "хозян", "хозяюш", "хренов", "хрень", "хуе", "хуесос", "хуи", "хуй", "хую", "хуя", "членосос", "чмошн", "шалав", "шлюх"];
var MASHA_BAD_WORDS = {"админ": 1, "администратор": 1, "алиса": 1, "альтушка": 1, "анал": 1, "анальная": 1, "анальный": 1, "баба": 1, "бабка": 1, "бабушка": 1, "баран": 1, "барин": 1, "батюшка": 1, "батя": 1, "бля": 1, "бляха": 1, "бог": 1, "богиня": 1, "божок": 1, "бос": 1, "брат": 1, "братан": 1, "братик": 1, "ваш": 1, "ваша": 1, "ваше": 1, "ваши": 1, "гей": 1, "гость": 1, "да": 1, "даун": 1, "девушка": 1, "дед": 1, "дедушка": 1, "декан": 1, "директор": 1, "доченька": 1, "дочка": 1, "дочь": 1, "друг": 1, "дура": 1, "дурак": 1, "дурачок": 1, "дурочка": 1, "дядя": 1, "е": 1, "ебан": 1, "ебаная": 1, "ебаное": 1, "ебанутый": 1, "ебаные": 1, "ебаный": 1, "еби": 1, "его": 1, "елда": 1, "елдак": 1, "жена": 1, "жид": 1, "зайка": 1, "зайчик": 1, "их": 1, "ишак": 1, "кацап": 1, "кирпич": 1, "князь": 1, "козел": 1, "козлина": 1, "колбаса": 1, "королева": 1, "король": 1, "котик": 1, "красавчик": 1, "кто": 1, "ладно": 1, "лох": 1, "лохушка": 1, "малыш": 1, "мама": 1, "мамка": 1, "мамочка": 1, "манда": 1, "манде": 1, "мандой": 1, "манду": 1, "мать": 1, "мое": 1, "мои": 1, "мой": 1, "москаль": 1, "моя": 1, "муж": 1, "мужик": 1, "начальник": 1, "наш": 1, "наша": 1, "наше": 1, "наши": 1, "негр": 1, "негры": 1, "нет": 1, "нига": 1, "никто": 1, "ничто": 1, "огурец": 1, "осел": 1, "ослина": 1, "отец": 1, "папа": 1, "папка": 1, "папочка": 1, "парень": 1, "пацан": 1, "педик": 1, "пельмень": 1, "петух": 1, "пидор": 1, "пизд": 1, "подруга": 1, "пока": 1, "пользователь": 1, "препод": 1, "преподаватель": 1, "привет": 1, "пупсик": 1, "раб": 1, "рабыня": 1, "ректор": 1, "робот": 1, "свекровь": 1, "секс": 1, "секси": 1, "сестра": 1, "сестренка": 1, "сири": 1, "скуф": 1, "слуга": 1, "сосать": 1, "соси": 1, "сосиска": 1, "сосун": 1, "спасибо": 1, "студент": 1, "сука": 1, "суки": 1, "сукой": 1, "суку": 1, "сын": 1, "сынок": 1, "сыночек": 1, "твари": 1, "тварь": 1, "тварюга": 1, "твое": 1, "твои": 1, "твой": 1, "твоя": 1, "телка": 1, "тетя": 1, "теща": 1, "тупая": 1, "тупица": 1, "тупой": 1, "урод": 1, "уродина": 1, "уродка": 1, "учитель": 1, "хакер": 1, "хач": 1, "хер": 1, "холоп": 1, "хохол": 1, "хрен": 1, "хуй": 1, "царица": 1, "царь": 1, "чел": 1, "человек": 1, "член": 1, "чмо": 1, "что": 1, "чувак": 1, "чурка": 1, "чурки": 1, "шейх": 1, "шеф": 1, "школьник": 1};
var MASHA_BAD_EN = ["fuck", "shit", "bitch", "dick", "cock", "pusy", "cunt", "ashole", "whore", "slut", "fagot", "niger", "niga", "hitler", "master", "dady", "porn", "pidor", "pidar", "pider", "pizd", "xozya", "hozya", "khozya", "povelitel", "gospodin", "blya", "suka", "eban", "yeban", "gandon", "shlyuha", "sheikh"];
var MASHA_BAD_EN_WORDS = {"admin": 1, "bro": 1, "dad": 1, "god": 1, "guest": 1, "king": 1, "mama": 1, "mom": 1, "none": 1, "null": 1, "papa": 1, "queen": 1, "robot": 1, "sex": 1, "sis": 1, "slave": 1, "suck": 1, "test": 1, "user": 1};
var _mashaValidating = false;

function MashaPhoneticVariants(low)
{
	if (!/[a-z]/.test(low)) return [];
	var s = low.replace(/ё/g, "е");
	for (var i = 0; i < MASHA_PHON_MULTI.length; i++)
	{
		s = s.split(MASHA_PHON_MULTI[i][0]).join(MASHA_PHON_MULTI[i][1]);
	}
	var combos = [
		["и", "ц", "кс"], ["й", "ц", "кс"],
		["и", "с", "кс"], ["й", "с", "кс"],
		["и", "ц", "х"], ["й", "с", "х"]
	];
	var out = [];
	for (var c = 0; c < combos.length; c++)
	{
		var res = "";
		for (var k = 0; k < s.length; k++)
		{
			var ch = s.charAt(k);
			if (ch === "y") res += combos[c][0];
			else if (ch === "c") res += combos[c][1];
			else if (ch === "x") res += combos[c][2];
			else res += MASHA_PHON_SINGLE[ch] || ch;
		}
		if (out.indexOf(res) === -1) out.push(res);
	}
	return out;
}

function CheckName(name)
{
	var s = String(name || "").trim().replace(/\s+/g, " ");
	if (s.length < 2 || s.length > 32) return false;
	if (!s.match(/^[а-яА-ЯёЁA-Za-z \-]+$/)) return false;
	var words = s.split(/[\s\-]+/).filter(Boolean);
	if (words.length === 0 || words.length > 2) return false;
	var low = s.toLowerCase().replace(/ё/g, "е");
	if (/(.)\1{3,}/.test(low)) return false;
	var asciiCompact = low.replace(/[^a-z]+/g, "").replace(/(.)\1+/g, "$1");
	if (asciiCompact)
	{
		for (var i = 0; i < MASHA_BAD_EN.length; i++)
		{
			if (asciiCompact.indexOf(MASHA_BAD_EN[i]) >= 0) return false;
		}
		if (MASHA_BAD_EN_WORDS[asciiCompact]) return false;
		for (var j = 0; j < words.length; j++)
		{
			var aw = words[j].toLowerCase().replace(/[^a-z]+/g, "").replace(/(.)\1+/g, "$1");
			if (aw && MASHA_BAD_EN_WORDS[aw]) return false;
		}
	}
	var folded = "";
	for (var k = 0; k < low.length; k++)
	{
		var ch = low.charAt(k);
		folded += MASHA_FOLD_MAP[ch] || ch;
	}
	var variants = [folded].concat(MashaPhoneticVariants(low));
	var hasValidCyr = false;
	for (var v = 0; v < variants.length; v++)
	{
		var varStr = variants[v];
		var spaced = varStr.replace(/[^а-я]+/g, " ").replace(/(.)\1+/g, "$1").trim();
		var compact = varStr.replace(/[^а-я]+/g, "").replace(/(.)\1+/g, "$1");
		if (!compact) continue;
		hasValidCyr = true;
		for (var m = 0; m < MASHA_BAD_SUB.length; m++)
		{
			if (compact.indexOf(MASHA_BAD_SUB[m]) >= 0) return false;
		}
		if (MASHA_BAD_WORDS[compact] || compact.indexOf("ебан") === 0) return false;
		var tokens = spaced.split(/\s+/);
		for (var n = 0; n < tokens.length; n++)
		{
			var tok = tokens[n];
			if (tok && (MASHA_BAD_WORDS[tok] || tok.indexOf("ебан") === 0)) return false;
		}
	}
	return hasValidCyr;
}

function DoEnter()
{
	if (_mashaValidating) return;
	var name = GetVirtualInputText('nameEdit').trim();
	if (name.length <= 0)
	{
		ShowError("Необходимо ввести имя!");
		PlaySpeech("Нужно обязательно ввести имя");
		return;
	}
	if (!CheckName(name))
	{
		ShowError("Пожалуйста, введите ваше настоящее имя.");
		PlaySpeech("Пожалуйста, введите ваше настоящее имя");
		return;
	}
	_mashaValidating = true;
	var targetUrl = 'addperson.php?name=' + encodeURIComponent(name);
	var xhr = window.XMLHttpRequest ? new XMLHttpRequest() : new ActiveXObject("Microsoft.XMLHTTP");
	xhr.timeout = 3500;
	var handled = false;
	function finishRedirect() {
		if (handled) return;
		handled = true;
		_mashaValidating = false;
		location = targetUrl;
	}
	xhr.onreadystatechange = function() {
		if (xhr.readyState !== 4 || handled) return;
		handled = true;
		_mashaValidating = false;
		if (xhr.status === 200) {
			try {
				var res = JSON.parse(xhr.responseText);
				if (res && res.ok === true) {
					location = targetUrl;
					return;
				}
				if (res && res.ok === false) {
					ShowError("Пожалуйста, введите ваше настоящее имя.");
					PlaySpeech("Пожалуйста, введите ваше настоящее имя");
					return;
				}
			} catch (e) {}
		}
		location = targetUrl;
	};
	xhr.ontimeout = finishRedirect;
	xhr.onerror = finishRedirect;
	try {
		xhr.open("GET", "http://127.0.0.1:8765/validate_name?name=" + encodeURIComponent(name), true);
		xhr.send();
	} catch (err) {
		finishRedirect();
	}
}

PlaySpeech("Давайте с Вами познакомимся. Как ваше имя?");

</script>

<?php BOTTOM(); ?>
