<?php

require_once("std.php");

session_start();

if (isset($_COOKIE['lang']))
	$GLOBALS['lang'] = $_COOKIE['lang'];
else
	$GLOBALS['lang'] = "";


function LangPrefix()
{
	if ($GLOBALS['lang'] !="") print $GLOBALS['lang']."-";
}

function TOP($backURL='index.php', $background='bg.jpg')
{
	header("Content-Type: text/html; charset=windows-1251", true);
	?>
<html>
<head>
	<meta name="viewport" content="initial-scale=1">
	<link rel="stylesheet" href="styles.css?v=modern4" type="text/css">
</head>
<body bgcolor="white">
	<script src='dynrobot.js' charset='windows-1251'></script>
	<script src='rombButtons.js?v=modern4'></script>
<?php if ($backURL != "") { ?>
	<div class="modern-topbar">
		<a id="modern-back-btn" class="modern-nav-btn" href="<?php print $backURL; ?>" onclick="try{PlaySpeech('');}catch(e){}">
			<span>&larr; Назад</span>
		</a>
		<a id="modern-home-btn" class="modern-nav-btn home" href="index.php" onclick="try{PlaySpeech('');}catch(e){}">
			<span>На главную</span>
		</a>
	</div>
	<script>
		var backURL = "<?php print $backURL; ?>";
		function _makeModernBtnProxy(el) {
			var obj = {};
			Object.defineProperty(obj, "visible", {
				get: function() { return !el || el.style.visibility !== "hidden"; },
				set: function(v) { if (el) { el.style.visibility = v ? "visible" : "hidden"; el.style.pointerEvents = v ? "auto" : "none"; } }
			});
			return obj;
		}
		var backBtn = _makeModernBtnProxy(document.getElementById("modern-back-btn"));
		var homeBtn = _makeModernBtnProxy(document.getElementById("modern-home-btn"));
	</script>
<?php } ?>
	<table width=<?php print SCREEN_WIDTH; ?> height=<?php print SCREEN_HEIGHT; ?> cellspacing=0 cellpadding=0>
		<tr>
			<td valign=top>
<?php
}

function BOTTOM()
{
?>
			</td>
		</tr>
</table>
</body>
</html>
<?php
}

function WAITING_OVERLAY($label = "Отправка...")
{
?>
	<img name=waiting class="masha-wait-trigger" src="data:image/gif;base64,R0lGODlhAQABAIAAAAAAAP///yH5BAEAAAAALAAAAAABAAEAAAIBRAA7" width=1 height=1 style="display:none">
	<div class="masha-wait-overlay">
		<div class="masha-wait-card">
			<div class="masha-wait-spinner"></div>
			<div class="masha-wait-text"><?php print $label; ?></div>
		</div>
	</div>
<?php
}


function EMAILPANEL($id)
{
?>
	<link rel="stylesheet" href="virtualkeyboard/styles.css?v=modern4" type="text/css">
	<script src='virtualkeyboard/virtualkeyboard.js'></script>

	<div id=<?php print $id; ?> style='display:none; z-index:101; position:absolute; left:0px; top:135px; width:100%;'>
	<table class=emailPanel cellpadding=4>
		<tr>
			<td class=emailPanel><?php
				if ($GLOBALS['lang'] == "") print "Введите Ваш E-mail:";
				else
				if ($GLOBALS['lang'] == "ozb") print "Elektron pochtangizni kiriting";
				else
				if ($GLOBALS['lang'] == "eng") print "Enter your e-mail:";
				?></td>
		</tr>
		<tr>
			<td>
				<table width=100% height=40 class=searchString><tr>
					<td>
						<table width=100% cellspacing=0 cellpadding=0>
							<tr>
								<td width=99% id=emailEdit class=searchString onclick='SetVirtualKeyboardFocus("emailEdit",64)'><font color=gray>e-mail</font></td>
								<td width=1%><img style="position:relative;left:6px;cursor:pointer" src='clear.png' onmousedown='this.src="cleardown.png"' onmouseup='this.src="clear.png";ClearVirtualInputText("emailEdit")' onmouseout='this.src="clear.png"' width=40 height=40></td>
							</tr>
						</table>
				   </td>
				</tr></table>
			</td>
		</tr>
		<tr>
			<td align=center>
				<table align=center height=40 cellspacing=12>
					<tr>
						<td class=sendButton onmousedown='this.className="sendButtonDown"' onmouseout='this.className="sendButton"' onmouseup='this.className="sendButton"; DoCancelEmail()'><?php
							if ($GLOBALS['lang']=="") print "Отмена";
							else
							if ($GLOBALS['lang']=="ozb") print "Bekor qilish";
							else
							if ($GLOBALS['lang']=="eng") print "Cancel";
							?></td>
  						<td class=sendButton onmousedown='this.className="sendButtonDown"' onmouseout='this.className="sendButton"' onmouseup='this.className="sendButton"; DoEnter()'><?php
  							if ($GLOBALS['lang']=="") print "Отправить";
  							else
  							if ($GLOBALS['lang']=="ozb") print "Yuborish";
  							else
  							if ($GLOBALS['lang']=="eng") print "Send";
  							?></td>
					</tr>
				</table>
			</td>
		</tr>
	</table>
	<script>
		VirtualKeyboard(true);
		SetVirtualKeyboardFocus('emailEdit',64);
	</script>
</div>
<?php
}

?>
