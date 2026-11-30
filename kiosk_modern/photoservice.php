<?php
require("design.php");
require("mails.php");


// использовать печать
define("IS_PRINT",false);

// используется удаленный принтер (печать через утилиту PrintClient)
define("IS_REMOTE_PRINTER", true);

// использовать e-mail
define("IS_EMAIL",true);

// использовать публикацию в соц.сети
define("IS_PUBLIC",false);

// абсолютный путь в файловой системе, куда будут сохраниться фото. Папка должна быть видна по HTTP
define("PHOTO_PATH",_slashes_(dirname(__FILE__))."/photo/");

// создавать уменьшенные копии фото
define("MAKE_SMALL_PHOTO",true);

// абсолютный путь в файловой системе, куда будут сохраниться уменьшенные фото. Папка должна быть видна по HTTP
define("SMALL_PHOTO_PATH",_slashes_(dirname(__FILE__))."/smallphoto/");


// та же папка, но по протоколу HTTP
define("PHOTO_HTTP_PATH","photo/");

// пути к файлам с масками. Здесь может быть несколько файлов
$MASK_FILE_NAMES = array("photomask.png");


// масштаб отображения
$scale = SCREEN_WIDTH / 1280.0;

// размер кадра при видео
$videoWidth = 640 * $scale;
$videoHeight = 480 * $scale;
$videoTop = 160;

$borderWidth = 0;

// высота кадра после фото. Соотношение сторон как на фотобумаге 10x15
$videoHeight2 = $videoWidth * 10 / 15;
//$videoHeight2 = $videoHeight;


if (isset($_GET['action']))
{
	$action = $_GET['action'];

	//------------------------------------------------
	// обработа на сервере команды отправки на email
	//------------------------------------------------
	if ($action == "email")
	{
		
		if (!$_GET['photo']) die("No photo");
		$photo = _param_($_GET['photo']);

		if (!$_GET['email']) die("No email");
		$email = _param_($_GET['email']);


		$attach = Array();
		$attach[0] = Array("image/jpeg", "photo.jpg");


		$f = fopen($photo,"rb");
		if (!$f) die("Can't open photo image!");
		$attach[0][2] = fread($f, 2000000);
		fclose($f);


		$f = fopen("mails\\maillogs.txt","a");
		if ($f)
		{
			fwrite($f,"$email\t$photo\n");
			fclose($f);
		}


		$subject = "Фото на память";
		$message = "Фото на память от робота";

		if (!SendMailTo($email, ROBOT_EMAIL, $subject, $message, false, $attach))
		{
			print "ERROR";
		}
		else
			print "OK";
		exit(0);
	}


	//----------------------------------------------------
	// обработа на сервере команды публикации в соцсети
	//----------------------------------------------------
	if ($action == "public")
	{
		
		if (!$_GET['photo']) die("No photo");
		$photo = $_GET['photo'];


		$prog = DYNROBOT_PATH . "socnets.exe";
		$cmd = "$prog \"$photo\" 2> mails\\socnets.log";
		if (system($cmd, $ret)===false)
		{
			die("Can't run socnets.exe!\n");
		}
		if ($ret == 0) print "OK"; else print "ERROR";
		exit(0);
	}
}




TOP();
?>
<link rel="stylesheet" href="virtualkeyboard/styles.css?v=modern4" type="text/css">
<script src='virtualkeyboard/virtualkeyboard.js?1'></script>

<h1>Сделать фото</h1>

<script>

videoTimer = 0;
freqDividerTimer = 0;
snapCounter = 0;
mode = 0;
photoAnimProgress = 0;

photoBtn = null;
againBtn = null;
emailBtn = null;
publicBtn = null;
printBtn = null;
leftBtn = null;
rightBtn = null;
videoMaskImg = null;

// передача в JavaScript массива фоторамок
maskFileNames = [
<?php
for($i=0; $i < count($MASK_FILE_NAMES); $i++)
{
	$fileName = _slashes_(dirname(__FILE__)). "/" . $MASK_FILE_NAMES[$i];
	if ($i > 0) print ", ";
	print "'$fileName'";
}
?>];

currentMaskIndex = 0;
smallMaskFileNames = [
<?php
$firstSmallMask = null;
for($i=0; $i < count($MASK_FILE_NAMES); $i++)
{
	$fileName = preg_replace("/\.png$/","-small.png", $MASK_FILE_NAMES[$i]);
	if ($firstSmallMask==null) $firstSmallMask = $fileName;
	if ($i > 0) print ", ";
	print "'$fileName'";
}
?>];



// play speech, только с выбором варианта из массива
function PlaySpeech2(ar)
{
	var n = parseInt(ar.length * Math.random());
	if (n >= ar.length) n = ar.length - 1;
    PlaySpeech(ar[n]);
}


// поверяет валидность email-адреса
function ValidateEmail(email)
{
    var re = /^(([^<>()[\]\\.,;:\s@"]+(\.[^<>()[\]\\.,;:\s@"]+)*)|(".+"))@((\[[0-9]{1,3}\.[0-9]{1,3}\.[0-9]{1,3}\.[0-9]{1,3}])|(([a-zA-Z\-0-9]+\.)+[a-zA-Z]{2,}))$/;
    return re.test(email);
}

shortPhotoFileName = "";
photoFileName = "";
voiceTimer = null;


// озвучить результаты анализатора качества фото
function SayResult(code, personCount)
{
	voiceTimer = null;
	if (code == -1) PlaySpeech2(['Ой, какая-то ошибка. Давайте попробуем ещё раз','Ой. Что-то не получилось. Давайте попробуем ещё раз','Ой. Ошибочка. Совсем заржавела моя камера. Давайте попробуем ещё раз','Ой. Не получилось. Давайте ещё раз']);
	else
	if (code == 1) PlaySpeech2(['Мне нравится как получилось','Очень хорошее фото','Мне очень нравится','По-моему, превосходно получилось','Великолепно получилось']);
	else
	if (code == 2) PlaySpeech2(['Мне кажется, что Вас плохо видно на фото. Может ещё разок','Мне кажется, что на фото не видно лиц. Может попробовать ещё разок','По-моему на фото плохо видно лица. Давайте ещё раз попробуем','Мне кажется на фото плохо видны лицы. Давайте попробуем ещё разок']);
	else
	if (code == 3) PlaySpeech2(['По-моему, на фото слишком темные лица получились. Может ещё раз, но не против света?','Мне кажется, на фото слишком темные лица. Может встать не против света?']);
	else
	if (code == 4) PlaySpeech2(['А где же ваша улыбка?','Мне кажется, если слегка улыбнуться, было бы лучше','Мне кажется, что на фото не хватает вашей улыбки']);
	else
	if (code == 5) PlaySpeech2(['Мне кажется, нужно сместиться влево','По-моему, нужно сместиться влево','Мне кажется, нужно встать чуточку левее','По-моему, нужно встать чуть-чуть левее']);
	else
	if (code == 6) PlaySpeech2(['Мне кажется, нужно сместиться вправо','По-моему, нужно сместиться вправо','Мне кажется, нужно встать чуточку правее','По-моему, нужно встать чуть-чуть правее']);
	else
	if (code == 7) PlaySpeech2(['Мне кажется, нужно подойти ближе','Мне кажется, что нужно подойти чуть ближе','Мне кажется, нужно встать чуть ближе','Мне кажется, нужно встать ближе','По-моему, нужно было встать чуть ближе','По-моему, вы очень далеко, нужно было встать ближе','По-моему, слишком далеко, нужно встать ближе']);
	else
	if (code == 8) PlaySpeech2(['Ой, мне кажется на фото вы слишком близко стоите. Нужно отойти назад','По-моему, на фото вы слишком близко стоите','Мне кажется, нужно было чуточку назад отойти','Мне кажется, получилось слишком близко. Нужно назад отойти']);
	else
	if (code == 9) PlaySpeech2(['По-моему, лицо получилось слишком низко. Нужно как-то по-другому встать','Мне кажется, что лицо слишком низко. Может поближе подойти?','Мне кажется, что на фото лицо слишком низко получилось. Может поближе встать?']);
	else
	if (code == 10) PlaySpeech2(['По-моему, на фото лицо слишком высоко. Не очень красиво получилось','По-моему, на фото слишком высоко лицо. Может назад отойти?','Мне кажется, что на фото слишком высоко получилось лицо. Может назад отойти?']);
}


// событие получения фото высокого разрешения
function OnPhotoResult(response)
{
	document.images['digits'].style.display="none";
	if (videoMaskImg) videoMaskImg.style.display="none";
	if (voiceTimer)
	{
		clearTimeout(voiceTimer);
		voiceTimer = null;
	}
	againBtn.visible=true;

	PlayWave("snap.wav");

	var img = document.images['videoImage'];
	img.height = <?php print $videoHeight2; ?>;
	if (response.indexOf("OK")>=0)
	{
		if (printBtn) printBtn.visible=true;
		if (emailBtn) emailBtn.visible=true;
		if (publicBtn) publicBtn.visible=true;

 		img.src="<?php print PHOTO_HTTP_PATH; ?>"+shortPhotoFileName;

   		var g = response.match(/RECOMMENDATION=(\d+)\s+PERSONS=(\d+)/);
		if (g) voiceTimer = setTimeout('SayResult('+g[1]+','+g[2]+')',2500);
   		return;
	}
	img.src='error.jpg';
	voiceTimer = setTimeout('SayResult(-1)',1000);
}

// на ошибку фотографирования
function OnPhotoError()
{
	document.images['digits'].style.display="none";
	if (videoMaskImg) videoMaskImg.style.display="none";
	if (voiceTimer)
	{
		clearTimeout(voiceTimer);
		voiceTimer = null;
	}
	againBtn.visible=true;

	var img = document.images['videoImage'];
	img.src='error.jpg';
	voiceTimer = setTimeout('SayResult(-1)',1000);
}


// функция непосредственно делает фото
function SnapPhoto()
{
	mode = 1;

	var dt = (new Date())-0;

	// формирование имени файла
	shortPhotoFileName = dt+".jpg";
	photoFileName = "<?php print PHOTO_PATH; ?>"+shortPhotoFileName;
	var maskFile = maskFileNames[currentMaskIndex];

	<?php
	if (MAKE_SMALL_PHOTO)
	{
	?>
	var smallFile = "&small="+encodeURIComponent("<?php print SMALL_PHOTO_PATH; ?>"+shortPhotoFileName);
	<?php
	}
	else
	{
	?>
	var smallFile = '';
	<?php
	}
	?>

	// отправка в DynRobot команды на фото
	var url = "/photo?photo="+encodeURIComponent(photoFileName)+smallFile+"&mask="+encodeURI(maskFile)+"&analyze=1";
	SendToRobot(url, OnPhotoResult, null, OnPhotoError);
}

function ApplyImageProgress(progress)
{
	if (progress < 0.0) progress = 0.0;
	else
	if (progress > 1.0) progress = 1.0;

	var x0 = <?php print ((SCREEN_WIDTH-$videoWidth)/2)-6;?>;
	var y0 = <?php print $videoTop-6;?>;
	var w0 = <?php print $videoWidth; ?>;
	var h0 = <?php print $videoHeight2; ?>;
	var x1 = 4;
	var y1 = 4;
	var w1 = 160;
	var h1 = 120;
	var imgObj = document.images['videoImage'];
	
	imgObj.style.left = parseInt(x0 + (x1 - x0) * progress) + "px";
	imgObj.style.top = parseInt(y0 + (y1 - y0) * progress) + "px";
	imgObj.width = parseInt(w0 + (w1 - w0) * progress);
	imgObj.height = parseInt(h0 + (h1 - h0) * progress);
}

frameDivider=0;
// событие таймера, 100 мс
function OnPSTimer()
{
	if (mode == 0)
	{
		frameDivider++;
		if (frameDivider>=2)
		{
			frameDivider = 0;
			// запрос кадров изображения
			document.images['videoImage'].src = 'http://127.0.0.1:5000/video?rnd=' + Math.random();
		}
	}

	if (mode == 2)
	{
		// анимация перехода в режим e-mail
		if (photoAnimProgress < 1.0)
		{
			photoAnimProgress+=0.2;
			ApplyImageProgress(photoAnimProgress);
		}
		else
		{
			mode = 3;
			document.getElementById('emailPanel').style.display="";
		}
	}

	if (mode == 4)
	{
		// анимация выхода из режима e-mail
		if (photoAnimProgress > 0)
		{
			photoAnimProgress-=0.2;
			ApplyImageProgress(photoAnimProgress);
		}
		else
		{
			mode = 1;

			againBtn.visible=true;
   			if (printBtn) printBtn.visible=true;
   			if (emailBtn) emailBtn.visible=true;
   			if (publicBtn) publicBtn.visible=true;
   			backBtn.visible=true;
			homeBtn.visible=true;
		}
	}





	if (snapCounter>0)
	{
		freqDividerTimer++;
		if (freqDividerTimer >=20)
		{
			freqDividerTimer = 0;
			snapCounter--;
			if (snapCounter == 2)
			{
				PlaySpeech2(["Улыбаемся","Улыбайтесь","Улыбнитесь","Улыбочку"]);
			}
			if (snapCounter == 1) SnapPhoto();
			if (snapCounter > 0)
			{
				document.images['digits'].style.display="";
				document.images['digits'].src=snapCounter+".png";
			}
		}
	}
}

// событие нажатия на кнопку "Фото"
function StartPhoto()
{
	if (voiceTimer)
	{
		clearTimeout(voiceTimer);
		voiceTimer = null;
	}
	if (mode == 0)
	{
		freqDividerTimer = 9;
		snapCounter = 4;
		photoBtn.visible=false;
		if (leftBtn) leftBtn.visible=false;
		if (rightBtn) rightBtn.visible=false;
	}
}


// событие нажатия на кнопку "Еще раз"
function DoAgain()
{
	if (voiceTimer)
	{
		clearTimeout(voiceTimer);
		voiceTimer = null;
	}

	if (printBtnTimeout)
	{
		clearTimeout(printBtnTimeout);
		printBtnTimeout = null;
	}

	mode = 0;
	photoBtn.visible=true;
	againBtn.visible=false;
	if (printBtn) printBtn.visible=false;
	if (emailBtn) emailBtn.visible=false;
	if (publicBtn) publicBtn.visible=false;
	if (leftBtn) leftBtn.visible=true;
	if (rightBtn) rightBtn.visible=true;
	document.images['digits'].style.display="none";
	if (videoMaskImg) videoMaskImg.style.display="none";
	document.images['videoImage'].height = <?php print $videoHeight; ?>;
}

printBtnTimeout = null;


// событие нажатие на кнопку "Печать"
function DoPrint()
{
	// для локальной печати используется утилита WinPrint2 на порту 8282,
	// для удаленной печати используется утилита PrintProvider на порту 8283
	var port = <?php print IS_REMOTE_PRINTER ? "8283" : "8282"; ?>;

	var url = "http://127.0.0.1:"+port+"/print?file="+encodeURI(photoFileName);
	
	var photoQuery = new XMLHttpRequest();
	photoQuery.onreadystatechange=function()
		{
			if (this.readyState==4)
			{
				if (this.status==200)
   				{
		   			if (this.responseText.indexOf("OK")>=0)
		   			{
   						PlaySpeech("Фото отправлено на печать");
   						printBtnTimeout = setTimeout(function()
   							{
   								printBtnTimeout = null;
   								printBtn.visible = true;
							}, 6000);
   						return;
					}
				}
				printBtn.visible = true;
				PlaySpeech("Что-то не получилось распечатать фото");
			}
   		};
	printBtn.visible = false;
	photoQuery.timeout = 3000;
	photoQuery.open("GET", url, true);
	photoQuery.send();
	
	
}


// событие нажатие на кнопку "E-mail"
function DoEmail()
{
	document.images['digits'].style.display="none";
	mode = 2;
	if (printBtnTimeout)
	{
		clearTimeout(printBtnTimeout);
		printBtnTimeout = null;
	}
	photoAnimProgress = 0.0;
	photoBtn.visible=false;
	againBtn.visible=false;
	backBtn.visible=false;
	homeBtn.visible=false;
	if (printBtn) printBtn.visible=false;
	if (emailBtn) emailBtn.visible=false;
	if (publicBtn) publicBtn.visible=false;
}


// событие нажатия на кнопку "Отмена" при вводе e-mail
function DoCancelEmail()
{
	mode = 4;
	document.getElementById('emailPanel').style.display="none";
}

// событие отправки e-mail
function OnEmailData()
{
	if (photoQuery.readyState==4)
	{
		if (photoQuery.status==200)
   		{
   			document.images['waiting'].style.display="none";
   			if (photoQuery.responseText.indexOf("OK")>=0)
   			{
   				photoQuery = null;
   				DoCancelEmail();
   				PlaySpeech("Фото отправлено на Ваш ящик");
   				return;
   			}
   			else
   			{
   				ShowError("Ошибка отправки почты!<br>("+photoQuery.responseText+")");
			}
   		}
   		else
   			ShowError("Ошибка отправки почты<br>(HTTP CODE:"+photoQuery.status+")");
   		document.getElementById('emailPanel').style.display="";
   		photoQuery = null;
	}
}



// событие нажатие на кнопку "Отправить" при написании e-mail
function DoEnter()
{
	var email = document.getElementById('emailEdit').innerText;

	if (!ValidateEmail(email))
	{
		ShowError("Неверно задан e-mail!");
		PlaySpeech("Пишите электронную почту правильно!");
		return;
	}

    var url = "photoservice.php?action=email&email="+encodeURI(email)+"&photo="+encodeURI(photoFileName);
	if (window.XMLHttpRequest)
	{
		photoQuery = new XMLHttpRequest();
  	}
	else
	{
  		photoQuery = new ActiveXObject("Microsoft.XMLHTTP");
	}

	photoQuery.onreadystatechange=OnEmailData;
	photoQuery.open("GET", url, true);
	photoQuery.send();
	document.getElementById('emailPanel').style.display="none";
	document.images['waiting'].style.display="";
}


// событие отправки данных публикации в интернет
function OnPublicData()
{
	if (photoQuery.readyState==4)
	{
		if (photoQuery.status==200)
   		{
   			document.images['waiting'].style.display="none";
   			if (photoQuery.responseText.indexOf("OK")>=0)
   			{
   				photoQuery = null;
   				PlaySpeech("Фото размещено на страница соц.сетей");
   				ShowMessage("Фото размещено в \"ВКонтакте\" и Facebook<br>Моя страница \"LisaSimson\"");
   				return;
   			}
   			else
   			{
   				ShowError("Ошибка размещения фото!<br>("+photoQuery.responseText+")");
			}
   		}
   		else
   			ShowError("Ошибка размещения фото<br>(HTTP CODE:"+photoQuery.status+")");
   		photoQuery = null;
	}
}



function DoPublic()
{
	returnTimer = 0;
	var url = "photoservice.php?action=public&photo="+encodeURI(photoFileName);
	if (window.XMLHttpRequest)
	{
		photoQuery = new XMLHttpRequest();
  	}
	else
	{
  		photoQuery = new ActiveXObject("Microsoft.XMLHTTP");
	}

	photoQuery.onreadystatechange=OnPublicData;
	photoQuery.open("GET", url, true);
	photoQuery.send();
	document.images['waiting'].style.display="";
}


function DoChangeMask(dir)
{
	currentMaskIndex+=dir;
	if (currentMaskIndex < 0) currentMaskIndex = smallMaskFileNames.length - 1;
	if (currentMaskIndex >=smallMaskFileNames.length) currentMaskIndex = 0;

	if (videoMaskImg) videoMaskImg.src = smallMaskFileNames[currentMaskIndex];
}


function SayPressPhoto()
{
	voiceTimer=null;
	PlaySpeech2(['Нажмите кнопку фото как будете готовы','Как будете готовы, нажмите кнопку фото','Чтобы сфотографироваться нужно нажать кнопку, фото']);
}

</script>

<img class=videoImageClass2
	name=videoImage
	style='position:absolute;left:<?php print ((SCREEN_WIDTH-$videoWidth)/2)-$borderWidth;?>px;top:<?php print ($videoTop-$borderWidth); ?>px'
	src='http://127.0.0.1:5000/video?rnd=<?php print rand(0,100000); ?>'
	width=<?php print $videoWidth; ?>
	height=<?php print $videoHeight; ?>
	>
<?php if (count($MASK_FILE_NAMES) > 1) { ?>
<img name=videoMask
	style='position:absolute;left:<?php print ((SCREEN_WIDTH-$videoWidth)/2);?>px;top:<?php print $videoTop; ?>px'
	src='<?php print $firstSmallMask; ?>'
	width=<?php print $videoWidth; ?>
	height=<?php print $videoHeight; ?>
	>
<?php } ?>





<script>

// масштаб. Не требуется, Если разработчик знает точный размер кнопок
scale = <?php print $scale; ?>;

screenWidth = <?php print SCREEN_WIDTH; ?>;

// размер кнопок
btnWidth = 168 * scale; 	// ширина кнопок
btnHeight = 168 * scale;	// высота кнопок
realBtnWidth = 135 * scale;	// ширина кнопок без учета тени и свечения
btnShape = "rect";		// форма кнопок: "circle", "rect", "romb"

lrBtnWidth = 46 * scale;
lrBtnHeight= 108 * scale;
lrBtnRealWidth = 46 * scale;

// координаты размещения кнопок
x1 = 160 * scale;
x2 = screenWidth - 160 * scale;

y1 = 370 * scale;
y2 = 574 * scale;



<?php if (count($MASK_FILE_NAMES) > 1) { ?>
videoMaskImg = document.images['videoMask'];
leftBtn = new Button(<?php print ((SCREEN_WIDTH - $videoWidth)/2 - 60); ?>,<?php print ($videoTop+$videoHeight/2); ?>,lrBtnWidth,lrBtnHeight,lrBtnRealWidth,'rect','leftBtn.png', function() { DoChangeMask(-1); });
rightBtn = new Button(<?php print ((SCREEN_WIDTH + $videoWidth)/2 + 60); ?>,<?php print ($videoTop+$videoHeight/2); ?>,lrBtnWidth,lrBtnHeight,lrBtnRealWidth,'rect','rightBtn.png', function() { DoChangeMask(1); });
<?php } ?>




photoBtn = new Button(x1,y1,btnWidth,btnHeight,realBtnWidth,btnShape,'photobtn.png', StartPhoto);

againBtn = new Button(x1,y1,btnWidth,btnHeight,realBtnWidth,btnShape,'againbtn.png', DoAgain);
againBtn.visible=false;

<?php if (IS_PRINT) { ?>
printBtn = new Button(x2,y2,btnWidth,btnHeight,realBtnWidth,btnShape,'printbtn.png', DoPrint);
printBtn.visible=false;
<?php } ?>


<?php if (IS_PUBLIC) { ?>
publicBtn = new Button(x1,y2,btnWidth,btnHeight,realBtnWidth,btnShape,'publicbtn.png', DoPublic);
publicBtn.visible=false;
<?php } ?>

<?php if (IS_EMAIL) { ?>
emailBtn = new Button(x2,y1,btnWidth,btnHeight,realBtnWidth,btnShape,'emailbtn.png', DoEmail);
emailBtn.visible=false;
<?php } ?>

</script>

<?php EMAILPANEL('emailPanel'); ?>
<?php WAITING_OVERLAY("Отправка..."); ?>
<img src='3.png' style='position:absolute; left:20px; top:<?php print $videoTop; ?>px; z-index:100; display:none' name='digits'>



<script>
Let = StartPhoto;
setInterval('OnPSTimer()', 50);
PlaySpeech2(["Давайте я Вас сфотографирую для истории","Давайте я вас сфотографирую на память","Давайте сделаем фото"]);
voiceTimer = setTimeout("SayPressPhoto()",7000);

// отправить в iScript команду блокировки поворотов головы
// кривляние головой робота, на которой расположена камера, ни к чему
SendToIScript('* LOCK HEAD');
</script>


<?php BOTTOM(); ?>