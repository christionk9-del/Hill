Scriptname PLF_FarmQuest extends Quest
{Shows the Plains Farm in the world as it is developed in Skyrim Ventures.}

; Fill these three in the Creation Kit. Everything you place for a level uses
; that level's marker as its enable parent, so it appears with the marker.
ObjectReference Property Level1Marker Auto
ObjectReference Property Level2Marker Auto
ObjectReference Property Level3Marker Auto

Actor Property PlayerRef Auto

int Shown = 0
int TestLevel = -1

; Don't change buildings while the player is this close, in game units
float Function SafeDistance()
	return 4000.0
EndFunction

Event OnInit()
	RegisterForSingleUpdateGameTime(0.1)
EndEvent

Event OnUpdateGameTime()
	RefreshFarm(false)
	RegisterForSingleUpdateGameTime(1.0)
EndEvent

; Reads the level from Skyrim Ventures without changing anything in it.
; Returns 0 if that mod is missing or the land isn't owned.
int Function VenturesLevel()
	SKV_EstateQuest estate = Game.GetFormFromFile(0x804, "SkyrimVentures.esp") as SKV_EstateQuest
	if !estate
		return 0
	endif
	if estate.OwnedValue(0) <= 0.0
		return 0
	endif
	; The level isn't public, so work it out from the weekly income. Guards
	; lower the income by their wage, which never overlaps the level below.
	float income = estate.PlotIncome(0)
	float wage = estate.GuardWage(0)
	int farmLevel = 3
	while farmLevel > 0
		if income >= estate.IncomeAt(0, farmLevel) - wage - 1.0
			return farmLevel
		endif
		farmLevel -= 1
	endwhile
	return 0
EndFunction

Function RefreshFarm(bool ignoreDistance)
	if !Level1Marker || !Level2Marker || !Level3Marker
		return
	endif
	int wanted = TestLevel
	if wanted < 0
		wanted = VenturesLevel()
	endif
	if wanted == Shown
		return
	endif
	if !ignoreDistance && PlayerRef.GetDistance(Level1Marker) < SafeDistance()
		return
	endif
	ShowMarker(Level1Marker, wanted >= 1)
	ShowMarker(Level2Marker, wanted >= 2)
	ShowMarker(Level3Marker, wanted >= 3)
	Shown = wanted
EndFunction

Function ShowMarker(ObjectReference marker, bool visible)
	if visible && marker.IsDisabled()
		marker.Enable()
	elseif !visible && !marker.IsDisabled()
		marker.Disable()
	endif
EndFunction

; ---------------------------------------------------------------- testing
; In the console:  cqf PLF_FarmQuest SetTestLevel 2
;                  cqf PLF_FarmQuest EndTest

Function SetTestLevel(int farmLevel)
	if !Level1Marker || !Level2Marker || !Level3Marker
		Debug.Notification("Plains Farm: the level markers aren't filled in.")
		return
	endif
	TestLevel = farmLevel
	RefreshFarm(true)
	Debug.Notification("Plains Farm: showing level " + farmLevel + ".")
EndFunction

Function EndTest()
	TestLevel = -1
	RefreshFarm(true)
	Debug.Notification("Plains Farm: back to your real level, " + Shown + ".")
EndFunction
