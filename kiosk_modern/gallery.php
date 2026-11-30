<?php

require("design.php");

define("IS_PRINT",false);
define("IS_REMOTE_PRINTER",true);
define("IS_EMAIL",true);
define("IS_PUBLIC",false);
define("PHOTOS_PER_ROW", 3);
define("PHOTO_PATH",_slashes_(dirname(__FILE__))."/photo/");
define("PHOTO_HTTP_PATH","photo/");
define("SMALL_PHOTO_PATH",_slashes_(dirname(__FILE__))."/smallphoto/");
define("SMALL_PHOTO_HTTP_PATH","smallphoto/");

function MashaGetAdminPin()
{
	$pin = "5555";
	$cfgPath = "C:/Masha_DeployV4.0.0/config/events.json";
	if (file_exists($cfgPath))
	{
		$raw = @file_get_contents($cfgPath);
		if ($raw !== false)
		{
			$data = @json_decode($raw, true);
			if (is_array($data) && isset($data["admin_pin"]))
			{
				$cand = trim((string)$data["admin_pin"]);
				if ($cand !== "") $pin = $cand;
			}
		}
	}
	return $pin;
}

if (isset($_GET['action']) && ($_GET['action'] === 'auth' || $_GET['action'] === 'delete'))
{
	header("Content-Type: application/json; charset=windows-1251", true);
	if ($_SERVER['REQUEST_METHOD'] !== 'POST')
	{
		header("HTTP/1.1 405 Method Not Allowed", true, 405);
		print json_encode(array("ok" => false, "error" => "method_not_allowed"));
		exit(0);
	}
	$pin = isset($_POST['pin']) ? trim((string)$_POST['pin']) : '';
	if ($pin !== MashaGetAdminPin())
	{
		header("HTTP/1.1 403 Forbidden", true, 403);
		print json_encode(array("ok" => false, "error" => "invalid_pin"));
		exit(0);
	}
	if ($_GET['action'] === 'auth')
	{
		print json_encode(array("ok" => true));
		exit(0);
	}
	$delFile = isset($_POST['file']) ? trim((string)$_POST['file']) : '';
	if (!preg_match('/^\d+\.(?:jpg|jpeg|png)$/i', $delFile))
	{
		header("HTTP/1.1 400 Bad Request", true, 400);
		print json_encode(array("ok" => false, "error" => "invalid_file"));
		exit(0);
	}
	$fullPath = PHOTO_PATH . $delFile;
	$smallPath = SMALL_PHOTO_PATH . $delFile;
	if (file_exists($fullPath)) @unlink($fullPath);
	if (file_exists($smallPath)) @unlink($smallPath);
	print json_encode(array("ok" => true, "file" => $delFile));
	exit(0);
}

function PRINT_SECRET_DELETE_JS()
{
?>
<script>
var mashaDelTimer = null;
var mashaDelFired = false;
var mashaDelStartX = 0;
var mashaDelStartY = 0;
var mashaDelTouchTs = 0;
var mashaDelModalOpen = false;

function MashaGetEventXY(ev) {
	if (!ev) return { x: 0, y: 0 };
	if (ev.touches && ev.touches.length > 0) return { x: ev.touches[0].clientX, y: ev.touches[0].clientY };
	if (ev.changedTouches && ev.changedTouches.length > 0) return { x: ev.changedTouches[0].clientX, y: ev.changedTouches[0].clientY };
	return { x: ev.clientX || 0, y: ev.clientY || 0 };
}

function MashaCancelDelHold() {
	if (mashaDelTimer) {
		clearTimeout(mashaDelTimer);
		mashaDelTimer = null;
	}
}

function MashaStopEv(ev) {
	if (ev && ev.stopPropagation) ev.stopPropagation();
}

function MashaEscHtml(s) {
	return String(s || "").replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;").replace(/"/g, "&quot;");
}

function MashaCloseDelModal() {
	MashaCancelDelHold();
	mashaDelModalOpen = false;
	var m = document.getElementById("masha-del-modal");
	if (m && m.parentNode) m.parentNode.removeChild(m);
}

function MashaPostForm(url, paramsObj, cb) {
	var parts = [];
	for (var k in paramsObj) {
		if (Object.prototype.hasOwnProperty.call(paramsObj, k)) {
			parts.push(encodeURIComponent(k) + "=" + encodeURIComponent(paramsObj[k]));
		}
	}
	var xhr = new XMLHttpRequest();
	xhr.open("POST", url, true);
	xhr.setRequestHeader("Content-Type", "application/x-www-form-urlencoded");
	xhr.timeout = 5000;
	xhr.onload = function() {
		var parsed = null;
		try { parsed = JSON.parse(xhr.responseText); } catch(e) {}
		cb(xhr.status, parsed);
	};
	xhr.onerror = function() { cb(0, null); };
	xhr.ontimeout = function() { cb(0, null); };
	xhr.send(parts.join("&"));
}

function MashaGetCachedPin() {
	try {
		var p = sessionStorage.getItem("masha_gal_pin") || "";
		var ts = parseInt(sessionStorage.getItem("masha_gal_pin_ts") || "0", 10);
		if (p && (Date.now() - ts) < 180000) return p;
	} catch(e) {}
	return "";
}

function MashaSetCachedPin(pin) {
	try {
		sessionStorage.setItem("masha_gal_pin", pin);
		sessionStorage.setItem("masha_gal_pin_ts", String(Date.now()));
	} catch(e) {}
}

function MashaClearCachedPin() {
	try {
		sessionStorage.removeItem("masha_gal_pin");
		sessionStorage.removeItem("masha_gal_pin_ts");
	} catch(e) {}
}

function MashaOpenDeleteModal(fileName, tileEl) {
	MashaCloseDelModal();
	mashaDelModalOpen = true;
	var enteredPin = "";

	var modal = document.createElement("div");
	modal.id = "masha-del-modal";
	var stopEvs = ["mousedown", "mousemove", "mouseup", "touchstart", "touchmove", "touchend", "click"];
	for (var si = 0; si < stopEvs.length; si++) {
		modal.addEventListener(stopEvs[si], MashaStopEv, false);
	}
	document.body.appendChild(modal);

	function btnCss(bg, border) {
		return "padding:12px 16px;border-radius:12px;border:1px solid " + (border || "rgba(255,255,255,0.2)") + ";background:" + bg + ";color:#fff;font-size:17px;font-weight:700;cursor:pointer;";
	}

	function renderConfirm(pin, errText) {
		var html = '<div id="masha-del-card" style="width:420px;max-width:92vw;background:#0f172a;border:1px solid rgba(255,255,255,0.2);border-radius:20px;padding:24px;color:#fff;text-align:center;box-shadow:0 18px 50px rgba(0,0,0,0.65);">';
		html += '<div style="font-size:21px;font-weight:700;margin-bottom:14px;">Удаление фотографии</div>';
		html += '<img src="smallphoto/' + MashaEscHtml(fileName) + '" onerror="this.src=\'photo/' + MashaEscHtml(fileName) + '\'" style="max-width:220px;max-height:150px;border-radius:12px;border:2px solid rgba(255,255,255,0.25);margin-bottom:10px;">';
		html += '<div style="font-size:13px;color:#94a3b8;margin-bottom:12px;">' + MashaEscHtml(fileName) + '</div>';
		html += '<div id="masha-del-err" style="min-height:20px;color:#f87171;font-size:14px;margin-bottom:10px;">' + MashaEscHtml(errText || "") + '</div>';
		html += '<div style="display:flex;gap:10px;justify-content:center;">';
		html += '<button type="button" id="masha-del-cancel" style="' + btnCss("#475569") + 'flex:1;">Отмена</button>';
		html += '<button type="button" id="masha-del-confirm" style="' + btnCss("#dc2626") + 'flex:2;">Удалить фото навсегда</button>';
		html += '</div></div>';
		modal.innerHTML = html;

		document.getElementById("masha-del-cancel").onclick = MashaCloseDelModal;
		var confBtn = document.getElementById("masha-del-confirm");
		confBtn.onclick = function() {
			confBtn.disabled = true;
			confBtn.textContent = "Удаление...";
			MashaPostForm("gallery.php?action=delete", { file: fileName, pin: pin }, function(code, res) {
				if (code === 200 && res && res.ok) {
					MashaSetCachedPin(pin);
					if (tileEl && tileEl.parentNode) {
						tileEl.parentNode.removeChild(tileEl);
						MashaCloseDelModal();
					} else {
						window.location.href = "gallery.php";
					}
				} else if (code === 403) {
					MashaClearCachedPin();
					enteredPin = "";
					renderPin("PIN-код не подходит");
				} else {
					confBtn.disabled = false;
					confBtn.textContent = "Удалить фото навсегда";
					var eEl = document.getElementById("masha-del-err");
					if (eEl) eEl.textContent = "Ошибка удаления (" + code + ")";
				}
			});
		};
	}

	function renderPin(errText) {
		var dots = "";
		for (var i = 0; i < 4; i++) {
			dots += (i < enteredPin.length) ? " * " : " _ ";
		}
		var html = '<div id="masha-del-card" style="width:360px;max-width:92vw;background:#0f172a;border:1px solid rgba(255,255,255,0.2);border-radius:20px;padding:22px;color:#fff;text-align:center;box-shadow:0 18px 50px rgba(0,0,0,0.65);">';
		html += '<div style="font-size:19px;font-weight:700;margin-bottom:6px;">Удаление фото</div>';
		html += '<div style="font-size:13px;color:#94a3b8;margin-bottom:12px;">Введите PIN администратора</div>';
		html += '<div style="font-size:28px;letter-spacing:6px;background:#1e293b;border-radius:10px;padding:10px;margin-bottom:10px;">' + dots + '</div>';
		html += '<div style="min-height:20px;color:#f87171;font-size:13px;margin-bottom:10px;">' + MashaEscHtml(errText || "") + '</div>';
		html += '<div style="display:grid;grid-template-columns:repeat(3,1fr);gap:8px;">';
		var keys = ["1","2","3","4","5","6","7","8","9","Del","0","OK"];
		for (var k = 0; k < keys.length; k++) {
			var kv = keys[k];
			var kbg = kv === "OK" ? "#16a34a" : (kv === "Del" ? "#475569" : "#1e293b");
			html += '<button type="button" data-del-pin="' + kv + '" style="padding:14px 0;font-size:18px;font-weight:700;border-radius:10px;border:1px solid rgba(255,255,255,0.15);background:' + kbg + ';color:#fff;cursor:pointer;">' + kv + '</button>';
		}
		html += '</div>';
		html += '<button type="button" id="masha-del-pin-cancel" style="' + btnCss("#334155") + 'width:100%;margin-top:12px;">Отмена</button>';
		html += '</div>';
		modal.innerHTML = html;

		var btns = modal.querySelectorAll("[data-del-pin]");
		for (var b = 0; b < btns.length; b++) {
			btns[b].onclick = function() {
				var key = this.getAttribute("data-del-pin");
				if (key === "Del") {
					enteredPin = enteredPin.slice(0, -1);
					renderPin("");
				} else if (key === "OK") {
					if (!enteredPin) return;
					var checkPin = enteredPin;
					MashaPostForm("gallery.php?action=auth", { pin: checkPin }, function(code, res) {
						if (code === 200 && res && res.ok) {
							MashaSetCachedPin(checkPin);
							renderConfirm(checkPin, "");
						} else {
							enteredPin = "";
							renderPin("Неверный PIN-код");
						}
					});
				} else if (enteredPin.length < 8) {
					enteredPin += key;
					renderPin("");
				}
			};
		}
		document.getElementById("masha-del-pin-cancel").onclick = MashaCloseDelModal;
	}

	var cachedPin = MashaGetCachedPin();
	if (cachedPin) {
		renderConfirm(cachedPin, "");
	} else {
		renderPin("");
	}
}
</script>
<?php
}

if (isset($_GET['file']))
{
	$file = basename((string)$_GET['file']);
	if (!preg_match('/^\d+\.jpg$/i', $file) || !file_exists(PHOTO_PATH . $file))
	{
		header("Location: gallery.php");
		exit(0);
	}

	$scale = SCREEN_WIDTH / 1280.0;
	$videoWidth = 600 * $scale;
	$videoHeight = 400 * $scale;
	$videoTop = 200 * $scale;

	TOP("gallery.php");
	?>
	<link rel="stylesheet" href="virtualkeyboard/styles.css?v=modern4" type="text/css">
	<script src='virtualkeyboard/virtualkeyboard.js'></script>
	<style>
	.img
	{
		border-style:solid;
		border-color:white;
		border-width:3px;
		box-shadow: 2px 2px 10px rgba(0,0,0,0.5);
	}
	</style>

	<h1>ФОТОАЛЬБОМ</h1>
	<?php PRINT_SECRET_DELETE_JS(); ?>
	<script>

	printBtnTimeout = null;
	photoFileName = "<?php print PHOTO_PATH . $file; ?>";
	singlePhotoFile = "<?php print $file; ?>";

	function ApplyImageProgress(progress)
    {
    	if (progress < 0.0) progress = 0.0;
    	else
    	if (progress > 1.0) progress = 1.0;

    	var x0 = <?php print ((SCREEN_WIDTH-$videoWidth)/2)-6;?>;
    	var y0 = <?php print $videoTop-6;?>;
    	var h0 = <?php print $videoHeight; ?>;
    	var x1 = 5;
    	var y1 = 5;
    	var h1 = 120;
    	var imgObj = document.images['photoImage'];
    	
    	imgObj.style.left = parseInt(x0 + (x1 - x0) * progress) + "px";
    	imgObj.style.top = parseInt(y0 + (y1 - y0) * progress) + "px";
    	imgObj.height = parseInt(h0 + (h1 - h0) * progress);
    }

	function ValidateEmail(email)
	{
    	var re = /^(([^<>()[\]\\.,;:\s@"]+(\.[^<>()[\]\\.,;:\s@"]+)*)|(".+"))@((\[[0-9]{1,3}\.[0-9]{1,3}\.[0-9]{1,3}\.[0-9]{1,3}])|(([a-zA-Z\-0-9]+\.)+[a-zA-Z]{2,}))$/;
	    return re.test(email);
	}

    function DoPrint()
    {
    	var port = <?php print IS_REMOTE_PRINTER ? 8283 : 8282; ?>;
    	var url = "http://127.0.0.1:"+port+"/print?file="+encodeURI(photoFileName);
    	var photoQuery = new XMLHttpRequest();

    	photoQuery.timeout = 3000;
    	photoQuery.onreadystatechange=function()
    		{
    			if (photoQuery.readyState==4)
            	{
            		if (this.status==200)
               		{
               			if (this.responseText.indexOf("OK")>=0)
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
            	}
    		};
    	photoQuery.open("GET", url, true);
    	photoQuery.send();
    	printBtn.visible=false;
    }

    function DoEmail()
    {
    	mode = 2;
    	if (printBtnTimeout)
    	{
    		clearTimeout(printBtnTimeout);
    		printBtnTimeout = null;
		}
    	photoAminProgress = 0.0;
    	backBtn.visible=false;
		homeBtn.visible=false;
		if (printBtn) printBtn.visible=false;
		if (emailBtn) emailBtn.visible=false;
		if (publicBtn) publicBtn.visible=false;
    }

    function DoCancelEmail()
    {
    	mode = 4;
    	returnTimer = 0;
    	document.getElementById('emailPanel').style.display="none";
    }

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

    function DoEnter()
    {
    	returnTimer = 0;
    	var email = document.getElementById('emailEdit').innerText;

    	if (!ValidateEmail(email))
    	{
    		ShowError("Неверно задан e-mail!");
    		PlaySpeech("Пишите электронную почту правильно!");
    		return;
    	}

        var url = "photoservice.php?action=email&email="+encodeURI(email)+"&photo="+encodeURI(photoFileName);
   		photoQuery = new XMLHttpRequest();
    	photoQuery.onreadystatechange=OnEmailData;
    	photoQuery.open("GET", url, true);
    	photoQuery.send();
    	document.getElementById('emailPanel').style.display="none";
    	document.images['waiting'].style.display="";
    }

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
   		photoQuery = new XMLHttpRequest();
    	photoQuery.onreadystatechange=OnPublicData;
    	photoQuery.open("GET", url, true);
    	photoQuery.send();
    	document.images['waiting'].style.display="";
    }

    mode = 1;
    photoAminProgress = 0.0;
    function OnPSTimer()
    {
    	if (mode == 2)
    	{
    		if (photoAminProgress < 1.0)
    		{
    			photoAminProgress+=0.15;
    			ApplyImageProgress(photoAminProgress);
    		}
    		else
    		{
    			mode = 3;
    			document.getElementById('emailPanel').style.display="";
    		}
    	}

    	if (mode == 4)
    	{
    		if (photoAminProgress > 0)
    		{
    			photoAminProgress-=0.15;
    			ApplyImageProgress(photoAminProgress);
    		}
    		else
    		{
    			mode = 1;

    			backBtn.visible = true;
    			homeBtn.visible = true;
    			if (printBtn) printBtn.visible=true;
    			if (emailBtn) emailBtn.visible=true;
    			if (publicBtn) publicBtn.visible=true;
    		}
    	}
    }
    setInterval('OnPSTimer()',50);

    function SinglePhotoHoldStart(ev)
    {
    	if (mode != 1 || mashaDelModalOpen) return;
    	if (ev && ev.type === "mousedown" && (Date.now() - mashaDelTouchTs < 550)) return;
    	var xy = MashaGetEventXY(ev);
    	mashaDelStartX = xy.x;
    	mashaDelStartY = xy.y;
    	mashaDelFired = false;
    	MashaCancelDelHold();
    	mashaDelTimer = setTimeout(function() {
    		mashaDelTimer = null;
    		if (mode != 1 || mashaDelModalOpen) return;
    		mashaDelFired = true;
    		MashaOpenDeleteModal(singlePhotoFile, null);
    	}, 2200);
    }

    function SinglePhotoHoldMove(ev)
    {
    	if (!mashaDelTimer) return;
    	var xy = MashaGetEventXY(ev);
    	if (Math.abs(xy.x - mashaDelStartX) > 20 || Math.abs(xy.y - mashaDelStartY) > 20)
    	{
    		MashaCancelDelHold();
    	}
    }

    function SinglePhotoHoldEnd(ev)
    {
    	if (ev && ev.type === "touchend") mashaDelTouchTs = Date.now();
    	MashaCancelDelHold();
    }

    </script>

    <img name=photoImage
    	class=img
    	draggable=false
    	oncontextmenu='return false;'
    	onmousedown='SinglePhotoHoldStart(event)'
    	onmousemove='SinglePhotoHoldMove(event)'
    	onmouseup='SinglePhotoHoldEnd(event)'
    	onmouseout='SinglePhotoHoldEnd(event)'
    	ontouchstart='SinglePhotoHoldStart(event)'
    	ontouchmove='SinglePhotoHoldMove(event)'
    	ontouchend='SinglePhotoHoldEnd(event)'
    	ontouchcancel='SinglePhotoHoldEnd(event)'
    	src="<?php print PHOTO_HTTP_PATH . $file; ?>"
    	height=<?php print $videoHeight; ?>
    	style='position:absolute;left:<?php print (SCREEN_WIDTH-$videoWidth)/2; ?>px;top:<?php print $videoTop; ?>px;'
    	>

    <script>
scale = <?php print $scale; ?>;
screenWidth = <?php print SCREEN_WIDTH; ?>;

btnWidth = 160;
btnHeight = 160;
realBtnWidth = 160;
btnShape = "rect";

printBtn=null;
emailBtn=null;
publicBtn=null;

x1 = 175 * scale;
x2 = screenWidth - 175 * scale;

y1 = 370 * scale;
y2 = 574 * scale;

<?php if (IS_PRINT) { ?>
printBtn = new Button(x2,y1,btnWidth,btnHeight,realBtnWidth,btnShape,'printbtn.png', DoPrint);
<?php } ?>

<?php if (IS_PUBLIC) { ?>
publicBtn = new Button(x2,y2,btnWidth,btnHeight,realBtnWidth,btnShape,'publicbtn.png', DoPublic);
<?php } ?>

<?php if (IS_EMAIL) { ?>
emailBtn = new Button(x1,y1,btnWidth,btnHeight,realBtnWidth,btnShape,'emailbtn.png', DoEmail);
<?php } ?>
    </script>

	<?php if (IS_EMAIL) EMAILPANEL('emailPanel'); ?>
	<?php if (IS_EMAIL || IS_PUBLIC) WAITING_OVERLAY("Отправка..."); ?>

	<?php
	BOTTOM();
	exit(0);
}

$files = array();
$dir = opendir(SMALL_PHOTO_PATH);
while($file = readdir($dir))
{
    if (preg_match('/^\d+\.jpg$/i', $file) && file_exists(PHOTO_PATH . $file) && @filesize(PHOTO_PATH . $file) > 0)
    {
		array_push($files, $file);
	}
}
closedir($dir);

function FileCmpFunc($a, $b)
{
	if ($a < $b) return 1;
	else
	if ($a > $b) return -1;
	return 0;
}

usort($files, "FileCmpFunc");

TOP();
?>

<style>
.img
{
	border-style:solid;
	border-color:white;
	border-width:4px;
	border-radius:10px;
	box-shadow: 2px 2px 10px rgba(0,0,0,0.35);
}

.imgdown
{
	border-style:solid;
	border-color:#F06E2D;
	border-width:4px;
	border-radius:10px;
	box-shadow: 2px 2px 12px rgba(240,110,45,0.45);
}
</style>

<?php PRINT_SECRET_DELETE_JS(); ?>

<script>
scrollMouseY = 0;
scrollMouseDown = false;
scrollingMode = false;
scrollOutTimeout = null;
scrollSpeed = 0;
lastScrollTime = new Date();
downImg = null;

function OnImgDown(ev, img, fileName)
{
	if (mashaDelModalOpen) return;
	if (ev && ev.type === "mousedown" && (Date.now() - mashaDelTouchTs < 550)) return;
	var xy = MashaGetEventXY(ev);
	mashaDelStartX = xy.x;
	mashaDelStartY = xy.y;
	mashaDelFired = false;
	downImg = img;
	downImg.className = "imgdown";
	MashaCancelDelHold();
	mashaDelTimer = setTimeout(function() {
		mashaDelTimer = null;
		if (mashaDelModalOpen || scrollingMode || downImg !== img) return;
		mashaDelFired = true;
		img.className = "img";
		downImg = null;
		ScrollCancel();
		var tileEl = img.parentNode;
		MashaOpenDeleteModal(fileName, tileEl);
	}, 2200);
}

function OnImgMove(ev, img)
{
	if (!mashaDelTimer) return;
	var xy = MashaGetEventXY(ev);
	if (Math.abs(xy.x - mashaDelStartX) > 20 || Math.abs(xy.y - mashaDelStartY) > 20)
	{
		MashaCancelDelHold();
	}
}

function OnImgUp(img)
{
	MashaCancelDelHold();
	if (downImg == img)
	{
		downImg.className = "img";
		downImg = null;
	}
}

function OnOpenImage(ev, fileName)
{
	if (ev && ev.type === "touchend") mashaDelTouchTs = Date.now();
	MashaCancelDelHold();
	if (mashaDelFired || mashaDelModalOpen)
	{
		if (downImg)
		{
			downImg.className = "img";
			downImg = null;
		}
		return;
	}
	if (ev && ev.type === "mouseup" && (Date.now() - mashaDelTouchTs < 550)) return;
	if (downImg)
	{
		downImg.className = "img";
		downImg = null;
		location = 'gallery.php?file='+encodeURI(fileName);
	}
}

function ClearScrollTimeout()
{
	if (scrollOutTimeout)
	{
		clearTimeout(scrollOutTimeout);
		scrollOutTimeout = null;
	}
}

function ScrollMouseDown(event, sender)
{
	if (mashaDelModalOpen) return;
	scrollMouseDown = true;
	scrollMouseY = event.pageY;
	lastScrollTime = new Date();
	ClearScrollTimeout();
}

function ScrollCancel()
{
	ClearScrollTimeout();
	scrollingMode=false;
	scrollMouseDown=false;
}

function ScrollMouseOut(sender)
{
	ClearScrollTimeout();
	scrollOutTimeout = setTimeout('ScrollCancel()', 500);
}

function ScrollMouseIn(sender)
{
	ClearScrollTimeout();
}

function ScrollMouseUp(event)
{
	ClearScrollTimeout();
	if (scrollingMode)
	{
		if (Math.abs(scrollSpeed) < 4) scrollSpeed = 0;
	}
	scrollingMode=false;
	scrollMouseDown=false;
}

document.body.addEventListener('mouseup',ScrollMouseUp);

function ScrollMouseMove(event, sender)
{
	if (!scrollMouseDown || mashaDelModalOpen) return;
	var mouseY = parseInt(event.pageY);
	if (Math.abs(mouseY - scrollMouseY) > 80)
	{
		scrollingMode = true;
		MashaCancelDelHold();
		if (downImg)
		{
			downImg.className = "img";
			downImg = null;
		}
	}
	if (scrollingMode)
	{
		var t = new Date();
		var dT = t - lastScrollTime;
		lastScrollTime = t;

		if (dT <= 0) dT = 100;

		scrollSpeed = (scrollMouseY - mouseY) * 50 / dT;
		sender.scrollTop = parseInt(sender.scrollTop) + (scrollMouseY - mouseY);
		scrollMouseY = mouseY;
	}
}

function ScrollTimer()
{
	if (scrollSpeed!=0 && !scrollingMode && !scrollMouseDown && !mashaDelModalOpen)
	{
		var scrollBox = document.getElementById('scrollBox');
		scrollBox.scrollTop = parseInt(scrollBox.scrollTop) + parseInt(scrollSpeed);
		scrollSpeed *= 0.95;
		if (Math.abs(scrollSpeed) < 5) scrollSpeed = 0;
	}
}
setInterval('ScrollTimer()', 100);

</script>

<h1>ФОТОАЛЬБОМ</h1>
<table width=<?php print (SCREEN_WIDTH - 40); ?> style='margin:0 auto;' cellspacing=10 cellpadding=0>
<tr><td height=1% align=center>Нажмите на фото, чтобы его увеличить</td></tr>
<tr><td height=99% class=pool>
	<div id=scrollBox style='width:100%;height:<?php print (SCREEN_HEIGHT - 220); ?>px;overflow-y:auto' onmousedown='ScrollMouseDown(event, this)' onmouseout='ScrollMouseOut(this)' onmouseover='ScrollMouseIn(this)' onmousemove='ScrollMouseMove(event,this)'>
		<div id="galleryGrid" class="gallery-grid">
		<?php
			$height = 200 * SCREEN_WIDTH / 1280.0;
			for($i=0; $i < count($files); $i++)
			{
				$f = $files[$i];
				print "<div class='gallery-tile' data-file=\"".$f."\"><img draggable=false oncontextmenu='return false;' src=\"".SMALL_PHOTO_HTTP_PATH . $f."\" height=$height class=img onmousedown='OnImgDown(event, this, \"".$f."\")' onmousemove='OnImgMove(event, this)' onmouseout='OnImgUp(this)' onmouseup='OnOpenImage(event, \"".$f."\")' ontouchstart='OnImgDown(event, this, \"".$f."\")' ontouchmove='OnImgMove(event, this)' ontouchcancel='OnImgUp(this)' ontouchend='OnOpenImage(event, \"".$f."\")'></div>\n";
			}
		?>
		</div>
	</div>
</td></tr>
</table>
<?php
BOTTOM();
?>
