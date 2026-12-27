Scriptname RNR_WorldQuest extends Quest
{How the world reacts to reputation: guards greet the player, and bounty hunters come for the evil.}

; This is separate from RNR_RenownQuest because properties and variables added
; to a quest that is already running may stay empty on existing saves.

Actor Property PlayerRef Auto
RNR_RenownQuest Property RenownQuest Auto
ActorBase Property HunterBase Auto

float NextGreeting = 0.0
Actor LastGuard
float NextHunt = 0.0
Actor[] Hunters

; ---------------------------------------------------------------- tuning

float Function CheckSeconds()
	return 10.0
EndFunction

; Days between greetings (3 hours)
float Function GreetingWait()
	return 0.125
EndFunction

; Days until the first hunters after becoming evil
float Function FirstHuntWait()
	return Utility.RandomFloat(1.0, 3.0)
EndFunction

float Function HuntWait()
	return Utility.RandomFloat(3.0, 6.0)
EndFunction

int Function HunterCount()
	return Utility.RandomInt(2, 3)
EndFunction

; ---------------------------------------------------------------- checks

Event OnInit()
	Hunters = new Actor[3]
	RegisterForSingleUpdate(CheckSeconds())
EndEvent

Event OnUpdate()
	int rank = RenownQuest.Rank()
	CheckHunters(rank)
	CheckGuards(rank)
	RegisterForSingleUpdate(CheckSeconds())
EndEvent

; ---------------------------------------------------------------- guards

Function CheckGuards(int rank)
	float now = Utility.GetCurrentGameTime()
	; Guards have nothing to say about someone neutral
	if rank == 3 || now < NextGreeting || PlayerRef.IsInCombat() || PlayerRef.IsSneaking()
		return
	endif
	Actor guard = FindGuard()
	if !guard
		return
	endif
	NextGreeting = now + GreetingWait()
	LastGuard = guard
	guard.SetLookAt(PlayerRef)
	Debug.Notification("Guard: " + Greeting(rank, Utility.RandomInt(0, 2)))
	Utility.Wait(4.0)
	guard.ClearLookAt()
EndFunction

; The game can only return a random nearby actor, so ask several times
Actor Function FindGuard()
	int tries = 0
	while tries < 10
		Actor who = Game.FindRandomActorFromRef(PlayerRef, 400.0)
		if who && who != PlayerRef && who != LastGuard
			if who.IsGuard() && !who.IsDead() && !who.IsInCombat() && !who.IsHostileToActor(PlayerRef)
				return who
			endif
		endif
		tries += 1
	endwhile
	return None
EndFunction

string Function Greeting(int rank, int which)
	if rank == 0
		return Pick(which, "Gods. It's you. Keep away from me.", "I know what you've done. We all do.", "Someone will collect on you, monster.")
	elseif rank == 1
		return Pick(which, "Your sort isn't welcome here.", "One wrong move. That's all I need.", "I've heard about you, and none of it's good.")
	elseif rank == 2
		return Pick(which, "I've got my eye on you.", "Keep your hands where I can see them.", "No trouble today. Understand?")
	elseif rank == 4
		return Pick(which, "Good to see you, friend.", "I've heard good things about you.", "Safe travels, friend.")
	elseif rank == 5
		return Pick(which, "It's an honor, hero.", "My children talk about you all day.", "The roads are safer because of you.")
	endif
	return Pick(which, "Divines bless you, saint.", "I'll tell my family I met you today.", "It's a better land with you in it.")
EndFunction

string Function Pick(int which, string a, string b, string c)
	if which == 0
		return a
	elseif which == 1
		return b
	endif
	return c
EndFunction

; ---------------------------------------------------------------- bounty hunters

Function CheckHunters(int rank)
	bool clear = CleanUp()
	if rank != 0
		NextHunt = 0.0
		return
	endif
	float now = Utility.GetCurrentGameTime()
	if NextHunt <= 0.0
		NextHunt = now + FirstHuntWait()
		Debug.Notification("There's a price on your head. Bounty hunters will come.")
		return
	endif
	if now >= NextHunt && clear && GoodMoment()
		NextHunt = now + HuntWait()
		Attack()
	endif
EndFunction

bool Function GoodMoment()
	if !Game.IsMovementControlsEnabled() || PlayerRef.IsInCombat() || PlayerRef.IsOnMount()
		return false
	endif
	Cell where = PlayerRef.GetParentCell()
	return where && !where.IsInterior()
EndFunction

Function Attack()
	Debug.Notification("Bounty hunters have found you!")
	int count = HunterCount()
	float angle = PlayerRef.GetAngleZ()
	float backX = Math.Sin(angle) * -700.0
	float backY = Math.Cos(angle) * -700.0
	int i = 0
	while i < count
		Actor hunter = PlayerRef.PlaceActorAtMe(HunterBase)
		if hunter
			hunter.MoveTo(PlayerRef, backX + i * 90.0, backY + i * 90.0, 50.0)
			hunter.StartCombat(PlayerRef)
			Hunters[i] = hunter
		endif
		i += 1
	endwhile
EndFunction

; Removes earlier hunters, dead or alive, once out of sight.
; Returns whether they are all gone.
bool Function CleanUp()
	bool clear = true
	int i = 0
	while i < Hunters.Length
		Actor hunter = Hunters[i]
		if hunter
			if hunter.Is3DLoaded()
				clear = false
			else
				hunter.Disable()
				hunter.Delete()
				Hunters[i] = None
			endif
		endif
		i += 1
	endwhile
	return clear
EndFunction
