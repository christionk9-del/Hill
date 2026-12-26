Scriptname SKV_CaravanQuest extends Quest
{Skyrim Ventures: back a Khajiit caravan and win big or lose the lot.}

Actor Property PlayerRef Auto
MiscObject Property Gold001 Auto

Message Property IdleMenu Auto
Message Property RoadMenu Auto
Message Property StakeMenu Auto
Message Property HelpMenu Auto
Message Property NoGoldMenu Auto
Message Property NothingMenu Auto

; Route values: 0 = no caravan out, 1 = Skyrim, 2 = Cyrodiil, 3 = Elsweyr
int Route = 0
int Stake = 0
int Winnings = 0
float ReturnDate = 0.0

; ---------------------------------------------------------------- tuning

float Function TravelDays(int kind)
	if kind == 1
		return 7.0
	elseif kind == 2
		return 14.0
	endif
	return 28.0
EndFunction

float Function LossChance(int kind)
	if kind == 1
		return 0.55
	elseif kind == 2
		return 0.7
	endif
	return 0.84
EndFunction

; What the caravan brings back, as a multiple of the stake. 0 = all lost.
float Function RollReturn(int kind)
	if Utility.RandomFloat(0.0, 1.0) < LossChance(kind)
		return 0.0
	endif
	if kind == 1
		return Utility.RandomFloat(2.0, 3.0)
	elseif kind == 2
		return Utility.RandomFloat(3.0, 5.0)
	endif
	return Utility.RandomFloat(5.0, 10.0)
EndFunction

string Function LossReason()
	int pick = Utility.RandomInt(0, 4)
	if pick == 0
		return "Bandits robbed your caravan."
	elseif pick == 1
		return "Corrupt guards seized your caravan's goods."
	elseif pick == 2
		return "A crooked partner ran off with your caravan's gold."
	elseif pick == 3
		return "A dragon burned your caravan."
	endif
	return "Your caravan was lost in a blizzard."
EndFunction

; ---------------------------------------------------------------- the journey

Event OnUpdateGameTime()
	CheckReturn()
EndEvent

Function ScheduleReturn()
	float hours = (ReturnDate - Utility.GetCurrentGameTime()) * 24.0
	if hours < 0.1
		hours = 0.1
	endif
	RegisterForSingleUpdateGameTime(hours)
EndFunction

Function CheckReturn()
	if Route == 0
		return
	endif
	if Utility.GetCurrentGameTime() < ReturnDate
		ScheduleReturn()
		return
	endif
	; Clear the trip before anything else, so it can never pay out twice
	int kind = Route
	int amount = Stake
	Route = 0
	Stake = 0
	int payout = Math.Floor(amount * RollReturn(kind))
	if payout > 0
		Winnings += payout
		Debug.Notification("Your caravan is back with " + payout + " gold for you. Find a Khajiit to collect it.")
	else
		Debug.Notification(LossReason() + " Your stake is lost.")
	endif
EndFunction

; ---------------------------------------------------------------- menus

Function OpenCaravan()
	bool done = false
	while !done
		CheckReturn()
		int gold = PlayerRef.GetItemCount(Gold001)
		int choice
		if Route == 0
			choice = IdleMenu.Show(Winnings, gold)
			if choice == 0
				SendCaravan(1)
			elseif choice == 1
				SendCaravan(2)
			elseif choice == 2
				SendCaravan(3)
			elseif choice == 3
				Collect()
			elseif choice == 4
				HelpMenu.Show()
			else
				done = true
			endif
		else
			choice = RoadMenu.Show(Stake, Math.Ceiling(ReturnDate - Utility.GetCurrentGameTime() - 0.01), Winnings, gold)
			if choice == 0
				Collect()
			elseif choice == 1
				HelpMenu.Show()
			else
				done = true
			endif
		endif
	endwhile
EndFunction

Function SendCaravan(int kind)
	int choice = StakeMenu.Show(TravelDays(kind), PlayerRef.GetItemCount(Gold001))
	int amount = 0
	if choice == 0
		amount = 500
	elseif choice == 1
		amount = 1000
	elseif choice == 2
		amount = 2500
	elseif choice == 3
		amount = 5000
	endif
	if amount == 0 || Route != 0
		return
	endif
	if PlayerRef.GetItemCount(Gold001) < amount
		NoGoldMenu.Show()
		return
	endif
	PlayerRef.RemoveItem(Gold001, amount)
	Stake = amount
	ReturnDate = Utility.GetCurrentGameTime() + TravelDays(kind)
	Route = kind
	ScheduleReturn()
EndFunction

Function Collect()
	int amount = Winnings
	if amount <= 0
		NothingMenu.Show()
		return
	endif
	Winnings = 0
	PlayerRef.AddItem(Gold001, amount)
EndFunction
