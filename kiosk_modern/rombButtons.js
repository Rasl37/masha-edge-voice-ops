rombButtons = new Array();


function Button(x, y, width, height, realWidth, shape, icon, onClick, txt)
{
	if (txt)
	{
		this.label = document.body.appendChild(document.createElement('SPAN'));
		this.label.style.fontSize=20;
		this.label.style.textAlign="center";
		this.label.innerHTML = txt;
		var L = this.label.getBoundingClientRect().width;
		this.label.style.position = "absolute";
		this.label.style.left = x - L / 2;
		this.label.style.top = y + 100;
		this.label.style.cursor = "pointer";
	}


	var inx = rombButtons.length;
	rombButtons.push(this);

	if (typeof onClick == "string")
	{
		this.onClick = function()
			{
				location = onClick;
			};
	}
	else
		this.onClick = onClick;
	this.image = new Image();
	document.body.appendChild(this.image);


	this.x = x;
	this.y = y;
	this.width = width;
	this.height = height;
	this.realWidth = realWidth;
	this.shape = shape;
	this.image.src = icon;
	this.image.style.position = "absolute";
	this.image.draggable = false;
	this.image.style.userSelect = "none";
	this.onTimer = null;
    
	Object.defineProperty(this, "visible",
			{
				get:function() { return this.image.style.display==""; },
				set:function(value)
				{
					this.image.style.display = value ? "" : "none";
					if (this.label)
					{
						this.label.style.display = value ? "" : "none";
					}
				}
			});

	this.down = false;
	this.a = 0.02;
	this.b = 0.95;
	this.pulsTimer = 40 + inx * 40;

	this.hitTest = function(mouseX, mouseY)
		{
			if (!this.visible) return false;
			if (this.label)
			{
				var lr = this.label.getBoundingClientRect();
				var lx = lr.left + window.pageXOffset;
				var ly = lr.top + window.pageYOffset;
				if (mouseX >= lx - 12 && mouseX <= lx + lr.width + 12 && mouseY >= ly - 12 && mouseY <= ly + lr.height + 12)
				{
					return true;
				}
			}
			if (this.shape == "romb")
			{
				var w = parseInt(this.realWidth * this.b);
				var d = Math.abs(mouseX - this.x) + Math.abs(mouseY - this.y);
				return (d < w/2);
			}
			else
			if (this.shape == "circle")
			{
				var dx = mouseX - this.x;
				var dy = mouseY - this.y;
				var r = (this.realWidth * this.b)/2.0;

				return (dx * dx + dy * dy < r * r);
			}
			else
			{
				var realHeight = this.height + width - realWidth;
				return Math.abs(mouseX - this.x) < realWidth/2 && Math.abs(mouseY - this.y) < realHeight/2;
			}
		};
	
	this.onTick = function()
		{
			var T = 0.1;
			var K = 53.0;
			var dT = 0.02;
			

			var eps = 1.0 - this.b;
			this.a +=(eps - this.a) * dT / T;
			this.b +=this.a * K * dT;

			if (this.down) this.b = 0.95;
			if (this.pulsTimer-- < 0)
			{
				this.pulsTimer = 40 * rombButtons.length;
				if (!this.down) this.a = 0.02;
			}

			var w = parseInt(this.width * this.b);
			var h = parseInt(this.height * this.b);

			if (Math.abs(this.a) < 0.001 && Math.abs(this.b - 1.0)<0.002) { w = this.width; h = this.height; }

			this.image.style.width = w + "px";
			this.image.style.height = h + "px";
			this.image.style.left = parseInt(this.x - w/2)+"px";
			this.image.style.top = parseInt(this.y - h/2)+"px";

			if (this.onTimer) this.onTimer(this);


		};
	this.onTick();
}


rombActiveButton = null;
lastMouseX = 0;
lastMouseY = 0;

function RombMouseDown(mouseX, mouseY)
{
	lastMouseX = mouseX;
	lastMouseY = mouseY;

	for(var i=0; i < rombButtons.length; i++)
	{
		if (rombButtons[i].hitTest(mouseX, mouseY))
		{
			rombActiveButton = rombButtons[i];
			rombButtons[i].down = true;
			break;
		}
	}
}

function RombMouseMove(mouseX, mouseY)
{
	lastMouseX = mouseX;
	lastMouseY = mouseY;

	/*
	if (rombActiveButton && !rombActiveButton.hitTest(mouseX, mouseY))
	{
		rombActiveButton.down = false;
		rombActiveButton = null;
	}
	*/
}

function RombMouseUp(mouseX,mouseY)
{
	if (rombActiveButton)
	{
		rombActiveButton.down = false;

		/*
		if (rombActiveButton.hitTest(mouseX, mouseY) && rombActiveButton.onClick)
		{
			rombActiveButton.onClick(rombActiveButton);
		}
		*/
		var btn = rombActiveButton;
		rombActiveButton = null;
		if (btn.onClick) btn.onClick(rombActiveButton);
		
	}
}

document.body.addEventListener("mousedown", function(event) { RombMouseDown(event.pageX,event.pageY); }, true);
document.body.addEventListener("mousemove", function(event) { RombMouseMove(event.pageX,event.pageY); }, true);
document.body.addEventListener("mouseup", function(event) { RombMouseUp(event.pageX,event.pageY); }, true);

document.body.addEventListener("touchstart", function(event) { RombMouseDown(event.targetTouches[0].pageX,event.targetTouches[0].pageY); }, true);
document.body.addEventListener("touchmove", function(event) { RombMouseMove(event.targetTouches[0].pageX,event.targetTouches[0].pageY); }, true);
document.body.addEventListener("touchend", function(event) { RombMouseUp(lastMouseX,lastMouseY); }, true);
document.body.addEventListener("touchcancel", function(event) { RombMouseUp(lastMouseX,lastMouseY); }, true);



setInterval(function()
		{
			for(var i=0; i < rombButtons.length; i++) rombButtons[i].onTick();	
		}, 50);
