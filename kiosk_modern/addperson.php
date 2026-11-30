<?php
require("design.php");

$GLOBALS['mysql'] = null;
$GLOBALS['masha_allowed_names'] = null;

define("ROBOT_IP", "127.0.0.1");

function NormalizeNameToWin1251($raw)
{
	$s = trim((string)$raw);
	if ($s === '') return '';
	if (preg_match('/[\x80-\xff]/', $s) && preg_match('//u', $s))
	{
		$s = UTF8ToWin1251($s);
	}
	return preg_replace('/\s+/', ' ', trim($s));
}

function PhoneticTranslitVariants($low)
{
	if (!preg_match('/[a-z]/', $low)) return array();
	$multi = array('shch'=>'щ','sch'=>'щ','zh'=>'ж','ch'=>'ч','sh'=>'ш','kh'=>'х','ts'=>'ц','tz'=>'ц','yu'=>'ю','ju'=>'ю','ya'=>'я','ja'=>'я','yo'=>'е','jo'=>'е','ye'=>'е','je'=>'е');
	$single = array('a'=>'а','b'=>'б','v'=>'в','w'=>'в','g'=>'г','d'=>'д','e'=>'е','z'=>'з','i'=>'и','j'=>'й','k'=>'к','l'=>'л','m'=>'м','n'=>'н','o'=>'о','p'=>'п','r'=>'р','s'=>'с','t'=>'т','u'=>'у','f'=>'ф','h'=>'х','q'=>'к');
	$s = strtr($low, $multi);
	$combos = array(
		array('и', 'ц', 'кс'), array('й', 'ц', 'кс'),
		array('и', 'с', 'кс'), array('й', 'с', 'кс'),
		array('и', 'ц', 'х'), array('й', 'с', 'х')
	);
	$out = array();
	foreach ($combos as $c)
	{
		$tbl = $single;
		$tbl['y'] = $c[0];
		$tbl['c'] = $c[1];
		$tbl['x'] = $c[2];
		$cand = strtr($s, $tbl);
		if (!in_array($cand, $out, true)) $out[] = $cand;
	}
	return $out;
}

function IsNameStage0($raw, $maxWords = 2)
{
	$s = NormalizeNameToWin1251($raw);
	$len = strlen($s);
	if ($len < 2 || $len > 32) return false;
	if (!preg_match('/^[а-яА-ЯёЁA-Za-z \-]+$/', $s)) return false;
	$words = preg_split('/[\s\-]+/', $s, -1, PREG_SPLIT_NO_EMPTY);
	if (empty($words) || count($words) > $maxWords) return false;
	$upMap = array('А'=>'а','Б'=>'б','В'=>'в','Г'=>'г','Д'=>'д','Е'=>'е','Ё'=>'е','ё'=>'е','Ж'=>'ж','З'=>'з','И'=>'и','Й'=>'й','К'=>'к','Л'=>'л','М'=>'м','Н'=>'н','О'=>'о','П'=>'п','Р'=>'р','С'=>'с','Т'=>'т','У'=>'у','Ф'=>'ф','Х'=>'х','Ц'=>'ц','Ч'=>'ч','Ш'=>'ш','Щ'=>'щ','Ъ'=>'ъ','Ы'=>'ы','Ь'=>'ь','Э'=>'э','Ю'=>'ю','Я'=>'я','A'=>'a','B'=>'b','C'=>'c','D'=>'d','E'=>'e','F'=>'f','G'=>'g','H'=>'h','I'=>'i','J'=>'j','K'=>'k','L'=>'l','M'=>'m','N'=>'n','O'=>'o','P'=>'p','Q'=>'q','R'=>'r','S'=>'s','T'=>'t','U'=>'u','V'=>'v','W'=>'w','X'=>'x','Y'=>'y','Z'=>'z');
	$low = strtr($s, $upMap);
	if (preg_match('/(.)\1{3,}/', $low)) return false;
	$asciiOnly = preg_replace('/[^a-z]+/', '', $low);
	$asciiCompact = preg_replace('/(.)\1+/', '$1', $asciiOnly);
	if ($asciiCompact !== '')
	{
		$badEnSub = array('fuck','shit','bitch','dick','cock','pusy','cunt','ashole','whore','slut','fagot','niger','niga','hitler','master','dady','porn','pidor','pidar','pider','pizd','xozya','hozya','khozya','povelitel','gospodin','blya','suka','eban','yeban','gandon','shlyuha','sheikh');
		foreach ($badEnSub as $b)
		{
			if (strpos($asciiCompact, $b) !== false) return false;
		}
		$badEnWords = array('admin'=>1,'bro'=>1,'dad'=>1,'god'=>1,'guest'=>1,'king'=>1,'mama'=>1,'mom'=>1,'none'=>1,'null'=>1,'papa'=>1,'queen'=>1,'robot'=>1,'sex'=>1,'sis'=>1,'slave'=>1,'suck'=>1,'test'=>1,'user'=>1);
		if (isset($badEnWords[$asciiCompact])) return false;
		foreach ($words as $w)
		{
			$aw = preg_replace('/(.)\1+/', '$1', preg_replace('/[^a-z]+/', '', strtr($w, $upMap)));
			if ($aw !== '' && isset($badEnWords[$aw])) return false;
		}
	}
	$foldMap = array('a'=>'а','b'=>'в','c'=>'с','d'=>'д','e'=>'е','f'=>'ф','g'=>'г','h'=>'н','i'=>'и','j'=>'ж','k'=>'к','l'=>'л','m'=>'м','n'=>'н','o'=>'о','p'=>'р','r'=>'р','s'=>'с','t'=>'т','u'=>'у','v'=>'в','w'=>'в','x'=>'х','y'=>'у','z'=>'з','0'=>'о','1'=>'и','3'=>'е','4'=>'ч','6'=>'б');
	$variants = array(strtr($low, $foldMap));
	foreach (PhoneticTranslitVariants($low) as $pv)
	{
		$variants[] = $pv;
	}
	$badSub = array('ахуе','бляд','блят','блять','вагин','владыка','властелин','всемогущ','выеб','выср','гандон','гитлер','гнид','говн','гомик','гомосек','гондон','господин','госпожа','дебил','дерьм','доеб','долбаеб','долбан','долбоеб','дроч','дьявол','ебал','ебана','ебанат','ебаны','ебат','ебис','еблан','ебло','ебну','ебт','ебут','ебуч','ебыр','жопа','жопк','жопн','жопо','жопу','заеб','залуп','заср','идиот','император','клитор','кретин','лошар','маньяк','минет','мраз','мудаеб','мудак','мудил','мудоеб','наеб','нахера','нахрен','наху','нацист','нигер','обеб','обоср','объеб','отеб','отсос','отъеб','охуе','паскуд','педерас','педик','пенис','перд','переб','петуш','пидар','пидарас','пидерас','пидор','пидорас','пидр','пизд','повелит','повелител','подонк','подонок','поеб','порн','похер','похрен','поху','приеб','прислуг','проеб','проср','проститут','рабовладел','разеб','разъеб','сатан','сволоч','сиски','сиськ','сиська','сперм','срака','сраная','сраны','срань','срать','сучар','сучк','съеб','сьеб','терорист','титьк','трахае','трахал','трахат','трахаю','трахн','убийц','ублюд','уеб','фашист','херня','херов','хозяин','хозяйк','хозяйн','хозян','хозяюш','хренов','хрень','хуе','хуесос','хуи','хуй','хую','хуя','членосос','чмошн','шалав','шлюх');
	$badWords = array('админ'=>1,'администратор'=>1,'алиса'=>1,'альтушка'=>1,'анал'=>1,'анальная'=>1,'анальный'=>1,'баба'=>1,'бабка'=>1,'бабушка'=>1,'баран'=>1,'барин'=>1,'батюшка'=>1,'батя'=>1,'бля'=>1,'бляха'=>1,'бог'=>1,'богиня'=>1,'божок'=>1,'бос'=>1,'брат'=>1,'братан'=>1,'братик'=>1,'ваш'=>1,'ваша'=>1,'ваше'=>1,'ваши'=>1,'гей'=>1,'гость'=>1,'да'=>1,'даун'=>1,'девушка'=>1,'дед'=>1,'дедушка'=>1,'декан'=>1,'директор'=>1,'доченька'=>1,'дочка'=>1,'дочь'=>1,'друг'=>1,'дура'=>1,'дурак'=>1,'дурачок'=>1,'дурочка'=>1,'дядя'=>1,'е'=>1,'ебан'=>1,'ебаная'=>1,'ебаное'=>1,'ебанутый'=>1,'ебаные'=>1,'ебаный'=>1,'еби'=>1,'его'=>1,'елда'=>1,'елдак'=>1,'жена'=>1,'жид'=>1,'зайка'=>1,'зайчик'=>1,'их'=>1,'ишак'=>1,'кацап'=>1,'кирпич'=>1,'князь'=>1,'козел'=>1,'козлина'=>1,'колбаса'=>1,'королева'=>1,'король'=>1,'котик'=>1,'красавчик'=>1,'кто'=>1,'ладно'=>1,'лох'=>1,'лохушка'=>1,'малыш'=>1,'мама'=>1,'мамка'=>1,'мамочка'=>1,'манда'=>1,'манде'=>1,'мандой'=>1,'манду'=>1,'мать'=>1,'мое'=>1,'мои'=>1,'мой'=>1,'москаль'=>1,'моя'=>1,'муж'=>1,'мужик'=>1,'начальник'=>1,'наш'=>1,'наша'=>1,'наше'=>1,'наши'=>1,'негр'=>1,'негры'=>1,'нет'=>1,'нига'=>1,'никто'=>1,'ничто'=>1,'огурец'=>1,'осел'=>1,'ослина'=>1,'отец'=>1,'папа'=>1,'папка'=>1,'папочка'=>1,'парень'=>1,'пацан'=>1,'педик'=>1,'пельмень'=>1,'петух'=>1,'пидор'=>1,'пизд'=>1,'подруга'=>1,'пока'=>1,'пользователь'=>1,'препод'=>1,'преподаватель'=>1,'привет'=>1,'пупсик'=>1,'раб'=>1,'рабыня'=>1,'ректор'=>1,'робот'=>1,'свекровь'=>1,'секс'=>1,'секси'=>1,'сестра'=>1,'сестренка'=>1,'сири'=>1,'скуф'=>1,'слуга'=>1,'сосать'=>1,'соси'=>1,'сосиска'=>1,'сосун'=>1,'спасибо'=>1,'студент'=>1,'сука'=>1,'суки'=>1,'сукой'=>1,'суку'=>1,'сын'=>1,'сынок'=>1,'сыночек'=>1,'твари'=>1,'тварь'=>1,'тварюга'=>1,'твое'=>1,'твои'=>1,'твой'=>1,'твоя'=>1,'телка'=>1,'тетя'=>1,'теща'=>1,'тупая'=>1,'тупица'=>1,'тупой'=>1,'урод'=>1,'уродина'=>1,'уродка'=>1,'учитель'=>1,'хакер'=>1,'хач'=>1,'хер'=>1,'холоп'=>1,'хохол'=>1,'хрен'=>1,'хуй'=>1,'царица'=>1,'царь'=>1,'чел'=>1,'человек'=>1,'член'=>1,'чмо'=>1,'что'=>1,'чувак'=>1,'чурка'=>1,'чурки'=>1,'шейх'=>1,'шеф'=>1,'школьник'=>1);
	$hasValidCyr = false;
	foreach ($variants as $varStr)
	{
		$spaced = trim(preg_replace('/(.)\1+/', '$1', preg_replace('/[^а-я]+/', ' ', $varStr)));
		$compact = preg_replace('/(.)\1+/', '$1', preg_replace('/[^а-я]+/', '', $varStr));
		if ($compact === '') continue;
		$hasValidCyr = true;
		foreach ($badSub as $b)
		{
			if (strpos($compact, $b) !== false) return false;
		}
		if (isset($badWords[$compact]) || strpos($compact, 'ебан') === 0) return false;
		$tokens = explode(' ', $spaced);
		foreach ($tokens as $tok)
		{
			if ($tok !== '' && (isset($badWords[$tok]) || strpos($tok, 'ебан') === 0)) return false;
		}
	}
	return $hasValidCyr ? $s : false;
}

function LoadAllowedNamesWin1251()
{
	if (is_array($GLOBALS['masha_allowed_names'])) return $GLOBALS['masha_allowed_names'];
	$upMap = array('А'=>'а','Б'=>'б','В'=>'в','Г'=>'г','Д'=>'д','Е'=>'е','Ё'=>'е','ё'=>'е','Ж'=>'ж','З'=>'з','И'=>'и','Й'=>'й','К'=>'к','Л'=>'л','М'=>'м','Н'=>'н','О'=>'о','П'=>'п','Р'=>'р','С'=>'с','Т'=>'т','У'=>'у','Ф'=>'ф','Х'=>'х','Ц'=>'ц','Ч'=>'ч','Ш'=>'ш','Щ'=>'щ','Ъ'=>'ъ','Ы'=>'ы','Ь'=>'ь','Э'=>'э','Ю'=>'ю','Я'=>'я','A'=>'a','B'=>'b','C'=>'c','D'=>'d','E'=>'e','F'=>'f','G'=>'g','H'=>'h','I'=>'i','J'=>'j','K'=>'k','L'=>'l','M'=>'m','N'=>'n','O'=>'o','P'=>'p','Q'=>'q','R'=>'r','S'=>'s','T'=>'t','U'=>'u','V'=>'v','W'=>'w','X'=>'x','Y'=>'y','Z'=>'z');
	$map = array();
	$path = "C:/Masha_DeployV4.0.0/config/allowed_names.json";
	$rawJson = @file_get_contents($path);
	if ($rawJson !== false)
	{
		$dec = @json_decode($rawJson, true);
		if (is_array($dec) && isset($dec['names']) && is_array($dec['names']))
		{
			foreach ($dec['names'] as $item)
			{
				$w = strtr(trim(UTF8ToWin1251((string)$item)), $upMap);
				if ($w !== '') $map[$w] = 1;
			}
		}
	}
	$GLOBALS['masha_allowed_names'] = $map;
	return $map;
}

function IsSingleWordWhitelisted($word, $upMap, $wl)
{
	$w = strtr(trim((string)$word), $upMap);
	if ($w === '') return false;
	if (isset($wl[$w])) return true;
	if (strpos($w, '-') !== false)
	{
		$parts = explode('-', $w);
		$cnt = 0;
		$allOk = true;
		foreach ($parts as $p)
		{
			if ($p === '') continue;
			$cnt++;
			if (!isset($wl[$p])) { $allOk = false; break; }
		}
		if ($cnt >= 2 && $allOk) return true;
	}
	foreach (PhoneticTranslitVariants($w) as $pv)
	{
		if (isset($wl[$pv])) return true;
	}
	return false;
}

function IsNameInOfflineWhitelist($cleanWin1251)
{
	$wl = LoadAllowedNamesWin1251();
	if (empty($wl)) return false;
	$upMap = array('А'=>'а','Б'=>'б','В'=>'в','Г'=>'г','Д'=>'д','Е'=>'е','Ё'=>'е','ё'=>'е','Ж'=>'ж','З'=>'з','И'=>'и','Й'=>'й','К'=>'к','Л'=>'л','М'=>'м','Н'=>'н','О'=>'о','П'=>'п','Р'=>'р','С'=>'с','Т'=>'т','У'=>'у','Ф'=>'ф','Х'=>'х','Ц'=>'ц','Ч'=>'ч','Ш'=>'ш','Щ'=>'щ','Ъ'=>'ъ','Ы'=>'ы','Ь'=>'ь','Э'=>'э','Ю'=>'ю','Я'=>'я','A'=>'a','B'=>'b','C'=>'c','D'=>'d','E'=>'e','F'=>'f','G'=>'g','H'=>'h','I'=>'i','J'=>'j','K'=>'k','L'=>'l','M'=>'m','N'=>'n','O'=>'o','P'=>'p','Q'=>'q','R'=>'r','S'=>'s','T'=>'t','U'=>'u','V'=>'v','W'=>'w','X'=>'x','Y'=>'y','Z'=>'z');
	$words = preg_split('/\s+/', trim($cleanWin1251), -1, PREG_SPLIT_NO_EMPTY);
	if (count($words) === 1)
	{
		return IsSingleWordWhitelisted($words[0], $upMap, $wl);
	}
	if (count($words) === 2)
	{
		if (!IsSingleWordWhitelisted($words[0], $upMap, $wl)) return false;
		$w2 = strtr(trim($words[1]), $upMap);
		if (strlen($w2) < 5) return false;
		$sufs = array('ович','евич','ич','овна','евна','ична','инична');
		foreach ($sufs as $suf)
		{
			$sl = strlen($suf);
			if (strlen($w2) >= $sl && substr($w2, -$sl) === $suf) return true;
		}
	}
	return false;
}

function IsNameAllowed($raw)
{
	$clean = IsNameStage0($raw, 2);
	if ($clean === false) return false;
	$utf8Name = Win1251ToUTF8($clean);
	$ctx = stream_context_create(array('http' => array('timeout' => 1.8)));
	$resp = @file_get_contents('http://127.0.0.1:8765/validate_name?name=' . urlencode($utf8Name), false, $ctx);
	if ($resp !== false)
	{
		$dec = @json_decode($resp, true);
		if (is_array($dec) && array_key_exists('ok', $dec))
		{
			return (bool)$dec['ok'];
		}
	}
	return IsNameInOfflineWhitelist($clean);
}

function MysqlOpen()
{
	if ($GLOBALS['mysql']) return $GLOBALS['mysql'];
	require_once("mysql_params.php");

	$mysql = mysqli_connect(MYSQL_HOST, MYSQL_USER, MYSQL_PASSWORD);
	if (mysqli_errno($mysql)) die(mysqli_error($mysql)." at line ".__LINE__." of file ".__FILE__);
	mysqli_select_db($mysql,MYSQL_DATABASE);

	if (mysqli_errno($mysql)) die(mysqli_error($mysql)." at line ".__LINE__." of file ".__FILE__);

	mysqli_query($mysql, 'SET CHARACTER SET utf8');
	mysqli_set_charset($mysql, "utf8");

	$GLOBALS['mysql'] = $mysql;
	return $mysql;
}


if (isset($_GET['action']))
{
	if ($_GET['action']=="add")
	{
		header("Content-Type: text/plain; charset=UTF-8", true);

		$name = _GET_('name');
		if (!IsNameAllowed($name))
		{
			print "ERR_BAD_NAME";
			exit(0);
		}
		$folder = _GET_('id');
		$gender = intval(_GET_('gender'));
		$age = intval(_GET_('age'));

		$mysql = MySQLOpen();

		$name = mysqli_escape_string($mysql, $name);
		$folder = mysqli_escape_string($mysql, $folder);
		mysqli_query($mysql, "INSERT INTO persons (`folder`,`name`,`gender`,`age`,`time`) VALUES ('$folder','$name',$gender,$age,NOW())");
		if (mysqli_errno($mysql)) die(mysqli_error($mysql)." at line ".__LINE__." of file ".__FILE__);
		$person = mysqli_insert_id($mysql);

		print "OK";
		exit(0);
	}

	if ($_GET['action']=="get")
	{
		header("Content-Type: text/plain; charset=UTF-8", true);

		$folder = _GET_('id');

		$mysql = MySQLOpen();

		$personName = '';
		$folder = mysqli_escape_string($mysql, $folder);
		$result = mysqli_query($mysql, "SELECT `name` FROM persons WHERE `folder`='$folder' LIMIT 1");
		if (mysqli_errno($mysql)) die(mysqli_error($mysql)." at line ".__LINE__." of file ".__FILE__);
		if ($row = mysqli_fetch_row($result)) $personName = $row[0];
		mysqli_free_result($result);
		if ($personName != '' && IsNameStage0($personName, 3) === false) $personName = '';

		print "PERSON $personName";
		exit(0);
	}


}


$videoWidth = 640;
$videoHeight = 480;
$videoTop = 230;

$rawGetName = isset($_GET['name']) ? $_GET['name'] : '';
$personName = NormalizeNameToWin1251($rawGetName);
if (!IsNameAllowed($personName))
{
	header("Location: handchunk.php");
	exit(0);
}

$back = "handchunk.php?name=".URLencode($personName);


TOP($back);
?>
<h1>ЗНАКОМСТВО С РОБОТОМ</h1>

<center>Запоминание лица</center>

<img class=videoImageClass2
	name=videoImage
	style='position:absolute;left:<?php print ((SCREEN_WIDTH-$videoWidth)/2)-6;?>px;top:<?php print ($videoTop-6); ?>px'
	src='http://<?php print ROBOT_IP; ?>:5000/video?rnd=<?php print rand(0,10000000); ?>'
	width=<?php print $videoWidth; ?>
	height=<?php print $videoHeight; ?>
	>

<img src='3.png' style='position:absolute; left:100px; top:120px; z-order:100; display:none' name='digits'>


<script>

frameDivider=0;
freqDividerTimer=0;
snapCounter = 0;
startTimer = 8000;
personName = "<?php print $personName; ?>";

function Back()
{
	location = "<?php print $back; ?>";
}


function GetPersonNameFromMySQL(personId)
{
	var url = 'addperson.php?action=get&id='+personId;
	var xhr;
	if (window.XMLHttpRequest)
		xhr = new XMLHttpRequest();
	else
  		xhr = new ActiveXObject("Microsoft.XMLHTTP");

	xhr.onreadystatechange=function()
		{
			if (this.readyState==4 && this.status == 200)
			{
				var g = this.responseText.match(/PERSON\s+(.*)/);
				if (g)
				{
					if (g[1]=='')
					{
						PlaySpeech("А я Вас уже знаю, только никак не могу вспомнить Ваше имя");
					}
					else
					{
						PlaySpeech("А я, кажется, Вас уже знаю. Вы - "+g[1]);
					}
				}
				else
				{
					ShowError(this.responseText);
					PlaySpeech("А я Вас уже знаю, только никак не могу вспомнить Ваше имя");
				}
			}
		};
	xhr.open("GET", url, true);
	xhr.send();
}




function AddPersonToMySQL(personId, gender, age)
{
	var url = 'addperson.php?action=add&name='+encodeURI(personName)+'&id='+personId+'&gender='+gender+'&age='+age;
	var xhr;
	if (window.XMLHttpRequest)
		xhr = new XMLHttpRequest();
	else
  		xhr = new ActiveXObject("Microsoft.XMLHTTP");

	xhr.onreadystatechange=function()
		{
			if (this.readyState==4 && this.status == 200)
			{
				if (this.responseText.indexOf("OK")>=0)
				{
					PlaySpeech("Очень хорошо, "+personName+", я Вас запомнила.");
					setTimeout('location="index.php"', 4500);
				}
				else
				{
					ShowError(this.responseText, "Back()");
					PlaySpeech("Ой, не удалось мне Вас запомнить");
				}
				
			}
		};
	xhr.open("GET", url, true);
	xhr.send();
}


function Snap()
{
	var personId = new Date()-0;

	var url = 'http://<?php print ROBOT_IP; ?>:5000/addperson?id='+personId+'&temp=0';
	var xhr;
	if (window.XMLHttpRequest)
		xhr = new XMLHttpRequest();
	else
  		xhr = new ActiveXObject("Microsoft.XMLHTTP");

	xhr.onreadystatechange=function()
		{
			if (this.readyState==4 && this.status == 200)
			{
				console.log(this.responseText);
				var g = this.responseText.match(/EXISTS (.+)/);
				if (g)
				{
					if (g[1].match(/\D/))
					{
						PlaySpeech("А я Вас уже знаю, вы, "+g[1]);
						return;
					}
						
					GetPersonNameFromMySQL(g[1]);
					return;
				}

                g = this.responseText.match(/OK person=(\d+)\s+gender=([^\s]+)\s+age=([^\s]+)/);
                if (g)
                {
                	PlayWave("snap.wav");
                	AddPersonToMySQL(g[1],g[2],g[3]);
				}
                else
                {
                	ShowError(this.responseText, "Back()");
                	PlaySpeech("Ой, что-то не получается Вас запомнить!");
                }
			}
		};

	xhr.open("GET", url, true);
	xhr.send();
}


function OnPSTimer()
{
	if (startTimer > 0)
	{
		startTimer-=50;
		if (startTimer<=0)
		{
			snapCounter = 3;
			PlaySpeech('Смотри те мне в лицо');
			document.images['digits'].style.display="";
			document.images['digits'].src=snapCounter+".png";
		}
	}
	
	frameDivider++;
	if (frameDivider>=3)
	{
		frameDivider = 0;
		var url = 'http://<?php print ROBOT_IP; ?>:5000/video?rnd=' + Math.random();
		if (snapCounter > 0) url +='facedetails=1&facerecognizer=1';
		document.images['videoImage'].src = url;
	}

	if (snapCounter>0)
	{
		freqDividerTimer++;
		if (freqDividerTimer >=30)
		{
			freqDividerTimer = 0;
			snapCounter--;
			if (snapCounter > 0)
			{
				document.images['digits'].style.display="";
				document.images['digits'].src=snapCounter+".png";
			}
			else
			{
				document.images['digits'].style.display="none";
				Snap();
			}
		}
	}
}

setInterval(OnPSTimer, 50);
PlaySpeech(personName+". Красивое имя. Дайте мне ещё раз взглянуть на Ваше лицо");
SendToIScript("* LOCK HEAD");


</script>


<?php BOTTOM(); ?>
