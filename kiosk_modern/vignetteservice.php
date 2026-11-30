<?php
require("design.php");
require("mails.php");

// абсолютный путь в файловой системе, куда будут сохраниться фото. Папка должна быть видна по HTTP
define("PHOTO_PATH",_slashes_(dirname(__FILE__))."/photo/");

// та же папка, но по протоколу HTTP
define("PHOTO_HTTP_PATH","photo/");

// абсолютный путь в файловой системе, куда будут сохраниться фото. Папка должна быть видна по HTTP
define("VIGNETTE_PATH",_slashes_(dirname(__FILE__))."/vignette/");


// использовать печать
define("IS_PRINT",false);

// использовать e-mail
define("IS_EMAIL",true);

// использовать опубликовать на соц-сетях
define("IS_PUBLIC",false);


// размер кадра
$scale = 1.4;

$videoWidth = 490*$scale;
$videoHeight = 640*$scale;
$videoTop = 70*$scale;

if (isset($_GET['action']))
{
	$action = $_GET['action'];

	if ($action == "email")
	{
		// обработа на сервере команды отправки на email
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


	if ($action == "public")
	{
		// обработа на сервере команды публикации вконтакте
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

<h1>Фото виньетки</h1>

<audio src='music.mp3' id=music></audio>

<script>

videoTimer = 0;
freqDividerTimer = 0;
snapCounter = 0;
mode = 0;
returnTimer = 0;
photoAnimProgress = 0;
maskIndex = 0;
shortPhotoFileName = "";
photoFileName = "";
save="";

photoBtn = null;
againBtn = null;
leftBtn = null;
rightBtn = null;
bonesBtn = null;
printBtn = null;
emailBtn = null;
publicBtn = null;


vignettes=[
<?php
$count = 0;
$dir = opendir(VIGNETTE_PATH);
if ($dir)
{
	while($file = readdir($dir))
	{
		if (preg_match("/\.png$/",$file))
		{
			if ($count>0) print ",";
			print "\"$file\"";
			$count++;
		}
	}
	closedir($dir);
}
?>];
maskCount = <?php print $count; ?>;

// поверяет валидность email-адреса
function ValidateEmail(email)
{
    var re = /^(([^<>()[\]\\.,;:\s@"]+(\.[^<>()[\]\\.,;:\s@"]+)*)|(".+"))@((\[[0-9]{1,3}\.[0-9]{1,3}\.[0-9]{1,3}\.[0-9]{1,3}])|(([a-zA-Z\-0-9]+\.)+[a-zA-Z]{2,}))$/;
    return re.test(email);
}



// функция непосредственно делает фото
function SnapPhoto()
{
	photoBtn.visible=false;
	bonesBtn.visible=false;
	leftBtn.visible=false;
	rightBtn.visible=false;


	againBtn.visible=true;
	if (printBtn) printBtn.visible=true;
	if (emailBtn) emailBtn.visible=true;
	if (publicBtn) publicBtn.visible=true;

   	
	var dt = new Date();

	// формирование имени файла
	shortPhotoFileName = dt.valueOf()+".jpg";
	photoFileName = "<?php print PHOTO_PATH; ?>"+shortPhotoFileName;
	save = photoFileName;

	PlayWave("snap.wav");
}


boneTimer = 0;
boneInterval = 0;
boneIntervalTimer = 0;
function StartBones()
{
	boneInterval = 450;
	boneIntervalTimer = 0;
	boneTimer = 12000;	// точное время, сколько звучит музыка!!!

	photoBtn.visible=false;
	bonesBtn.visible=false;
	leftBtn.visible=false;
	rightBtn.visible=false;

	music.volume=0.3;
	music.play();
}


function ApplyImageProgress(progress)
{
	if (progress < 0.0) progress = 0.0;
	else
	if (progress > 1.0) progress = 1.0;

	var x0 = <?php print ((SCREEN_WIDTH-$videoWidth)/2)-6; ?>;
	var y0 = <?php print $videoTop-6; ?>;
	var w0 = <?php print $videoWidth; ?>;
	var h0 = <?php print $videoHeight; ?>;
	var x1 = 4;
	var y1 = 4;
	var w1 = 43;
	var h1 = 60;
	var imgObj = document.images['videoImage'];
	
	imgObj.style.left = parseInt(x0 + (x1 - x0) * progress) + "px";
	imgObj.style.top = parseInt(y0 + (y1 - y0) * progress) + "px";
	imgObj.width = parseInt(w0 + (w1 - w0) * progress);
	imgObj.height = parseInt(h0 + (h1 - h0) * progress);
}

frameDivider = 0;

// событие таймера, 50 мс
function OnPSTimer()
{
	// таймер лотереи
	if (boneTimer > 0)
	{
		boneTimer-=50;
		if (boneTimer <= 0)
		{
			SnapPhoto();
		}
		boneIntervalTimer+=50;
		if (boneIntervalTimer >= boneInterval)
		{
			// генерируем неповтояющийся номер виньтеки
			if (maskCount > 1)
			{
				while(1)
				{
					var n = Math.round(Math.random() * maskCount) + 1;
					if (n != maskIndex)
					{
						maskIndex = n;
						break;
					}
				}
			}	
			boneIntervalTimer = 0;
		}
	}	


	if (mode == 0)
	{
		// запрос очередного кадра изображения
		frameDivider++;
		if (frameDivider>=5)
		{
			frameDivider = 0;
			document.images['videoImage'].src = 'http://127.0.0.1:5000/vignette?mask='+encodeURI('<?php print VIGNETTE_PATH; ?>'+vignettes[maskIndex])+'&save='+encodeURI(save)+'&rnd=' + Math.random();
			if (save!="")
			{
				save="";
				mode = 1;
			}
		}
	}

	if (mode == 2)
	{
		// анимация перехода в режим e-mail
		if (photoAnimProgress < 1.0)
		{
			photoAnimProgress+=0.15;
			ApplyImageProgress(photoAnimProgress);
		}
		else
		{
			// по окочанию анимации перехода в режим e-mail
			mode = 3;
			document.getElementById('emailPanel').style.display="";
		}
	}

	if (mode == 4)
	{
		// анимация выхода из режима e-mail
		if (photoAnimProgress > 0.0)
		{
			photoAnimProgress-=0.15;
			ApplyImageProgress(photoAnimProgress);
		}
		else
		{
			// по окочанию выхода из анимации выхода из режима e-mail
			mode = 1;

			homeBtn.visible = true;
			backBtn.visible = true;

			againBtn.visible=true;
			if (printBtn) printBtn.visible=true;
			if (emailBtn) emailBtn.visible=true;
			if (publicBtn) publicBtn.visible=true;
			backBtn.visible=true;
			homeBtn.visible=true;
		}
	}


	// таймер отчета обратного времени перед съемкой кадра
	if (snapCounter>0)
	{
		freqDividerTimer++;
		if (freqDividerTimer >=20)
		{
			freqDividerTimer = 0;
			snapCounter--;
			if (snapCounter == 0)
			{
				document.images['digits'].style.display="none";
				SnapPhoto();
			}
			else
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
	photoBtn.visible = false;
	bonesBtn.visible = false;
	if (mode == 0)
	{
		freqDividerTimer = 9;
		snapCounter = 4;
	}
}

// нажатие на кнопку "Предыдущая виньетка"
function DoPrevMask()
{
	maskIndex--;
	if (maskIndex < 0) maskIndex = maskCount;
}

// нажатие на кнопку "Следующая виньетка"
function DoNextMask()
{
	maskIndex++;
	if (maskIndex >= maskCount) maskIndex = 0;
}

photoBtnTimeout = null;


// событие нажатия на кнопку "Еще раз"
function DoAgain()
{
	mode = 0;
	photoBtn.visible=true;
	bonesBtn.visible=true;
	leftBtn.visible=true;
	rightBtn.visible=true;

	if (photoBtnTimeout)
	{
		clearTimeout(photoBtnTimeout);
		photoBtnTimeout = null;
	}
	
	againBtn.visible=false;
	if (printBtn) printBtn.visible=false;
	if (emailBtn) emailBtn.visible=false;
	if (publicBtn) publicBtn.visible=false;
	document.images['digits'].style.display="none";
}


// событие получения данных о состоянии отправки на печать
function OnPrintData()
{
	if (photoQuery.readyState==4)
	{
		if (photoQuery.status==200)
   		{
   			if (photoQuery.responseText.indexOf("OK")>=0)
   			{
   				PlaySpeech("Фото отправлено на печать");

   				printBtnTimeout = setTimeout(function()
   					{
						photoBtnTimeout = null;
						printBtn.visible = true;
					},6000);
   				return;
			}
   		}
		PlaySpeech("Что-то не получилось распечатать фото");
		printBtn.visible = true;
   		photoQuery = null;
	}
}


// событие нажатие на кнопку "Печать"
function DoPrint()
{
	var url = "http://127.0.0.1:8283/print?file="+encodeURI(photoFileName);
	if (window.XMLHttpRequest)
	{
		photoQuery = new XMLHttpRequest();
  	}
	else
	{
  		photoQuery = new ActiveXObject("Microsoft.XMLHTTP");
	}

	printBtn.visible = false;
	photoQuery.onreadystatechange=OnPrintData;
	photoQuery.timeout=4000;
	photoQuery.open("GET", url, true);
	photoQuery.send();
	
}


// событие нажатие на кнопку "E-mail"
function DoEmail()
{
	document.images['digits'].style.display="none";
	mode = 2;
	photoPos = 0;

	if (photoBtnTimeout)
	{
		clearTimeout(photoBtnTimeout);
		photoBtnTimeout = null;
	}

	homeBtn.visible = false;
	backBtn.visible = false;

	photoBtn.visible=false;
	bonesBtn.visible=false;
	leftBtn.visible=false;
	rightBtn.visible=false;
	againBtn.visible=false;
	if (printBtn) printBtn.visible=false;
	if (emailBtn) emailBtn.visible=false;
	if (publicBtn) publicBtn.visible=false;
	backBtn.visible=false;
	homeBtn.visible=false;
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
	returnTimer = 0;
	var email = document.getElementById('emailEdit').innerText;

	if (!ValidateEmail(email))
	{
		ShowError("Неверно задан e-mail!");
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

</script>



<img class=videoImageClass2
	name=videoImage 
	style='position:absolute;top:<?php print $videoTop; ?>px;left:<?php print ((SCREEN_WIDTH-$videoWidth)/2); ?>px'
	src='http://127.0.0.1:5000/vignette?mask=<?php print VIGNETTE_PATH; ?>1.png&rnd=<?php print rand(0,10000000); ?>'
	width='<?php print $videoWidth; ?>'
	height='<?php print $videoHeight; ?>'>


<script>
// размер кнопок
scale = <?php print $scale; ?>;

btnWidth = 168 * scale; 	// ширина кнопок
btnHeight = 168 * scale;	// высота кнопок
realBtnWidth = 168 * scale;	// ширина кнопок без учета тени и свечения
btnShape = "rect";		// форма кнопок: "circle", "rect", "romb"

btnY = 310* scale;
btnY2 = 526 * scale;

// размер кнопок со стрелочками
lrBtnWidth = 60 * scale;
lrBtnHeight= 120 * scale;
lrBtnRealWidth = 60 * scale;



leftBtn = new Button(<?php print ((SCREEN_WIDTH - $videoWidth)/2 - 60); ?>,<?php print ($videoTop + $videoHeight/2); ?>,lrBtnWidth,lrBtnHeight,lrBtnRealWidth,'rect','leftBtn.png', DoPrevMask);
rightBtn = new Button(<?php print ((SCREEN_WIDTH + $videoWidth)/2 + 60); ?>,<?php print ($videoTop + $videoHeight/2); ?>,lrBtnWidth,lrBtnHeight,lrBtnRealWidth,'rect','rightBtn.png', DoNextMask);

photoBtn = new Button(190,btnY,btnWidth,btnHeight,realBtnWidth,btnShape,'photobtn.png', StartPhoto);
bonesBtn = new Button(<?php print (SCREEN_WIDTH - 190); ?>,btnY,btnWidth,btnHeight,realBtnWidth,'circle','bonesbtn.png', StartBones);


againBtn = new Button(190,btnY,btnWidth,btnHeight,realBtnWidth,btnShape,'againbtn.png', DoAgain);
againBtn.visible=false;



<?php if (IS_PUBLIC) { ?>
publicBtn = new Button(114,btnY2,btnWidth,btnHeight,realBtnWidth,btnShape,'publicbtn.png', DoPublic);
publicBtn.visible=false;
<?php } ?>

<?php if (IS_EMAIL) { ?>
emailBtn = new Button(<?php print (SCREEN_WIDTH - 190); ?>,btnY,btnWidth,btnHeight,realBtnWidth,btnShape,'emailbtn.png', DoEmail);
emailBtn.visible=false;
<?php } ?>

<?php if (IS_PRINT) { ?>
printBtn = new Button(<?php print (SCREEN_WIDTH - 190); ?>,btnY2,btnWidth,btnHeight,realBtnWidth,btnShape,'printbtn.png', DoPrint);
printBtn.visible=false;
<?php } ?>




</script>

<?php EMAILPANEL('emailPanel'); ?>

<?php WAITING_OVERLAY("Отправка..."); ?>
<img src='3.png' style='position:absolute; left:50px; top:300px; z-order:100; display:none' name='digits'>

<script>
setInterval('OnPSTimer()', 50);
PlaySpeech("Выберите картинку и подставьте своё лицо, или нажмите кнопку лотерея, будет весело");
SendToIScript('* LOCK HEAD');
</script>


<?php BOTTOM(); ?>