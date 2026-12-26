Scriptname SKV_PeopleQuest extends Quest
{Skyrim Ventures: works out who the player is standing with, for deals that must be made in person.}

Actor Property PlayerRef Auto
Race Property KhajiitRace Auto
Faction Property MerchantFaction Auto
Faction Property JarlFaction Auto
Quest Property DragonRising Auto

; Two people for each business, in ledger order
ActorBase[] Property Owners Auto
; Two stewards for each hold that has land for sale, in tax order
ActorBase[] Property Stewards Auto

; All nine holds: Whiterun, the Reach, Haafingar, the Rift, then the rest
Faction[] Property HoldFactions Auto
Quest[] Property ThaneQuests Auto

bool Khajiit = false
bool Merchant = false
bool Jarl = false
bool TrustedJarl = false
bool[] OwnerHere
bool[] LandSellerHere

float Function TalkingDistance()
	return 300.0
EndFunction

; Checks everyone within a few steps. The game can only return a random actor
; near a point, so ask enough times to be nearly sure of meeting everyone.
Function Look()
	Khajiit = false
	Merchant = false
	Jarl = false
	TrustedJarl = false
	OwnerHere = new bool[5]
	LandSellerHere = new bool[4]
	Actor last = None
	int tries = 0
	while tries < 30
		Actor who = Game.FindRandomActorFromRef(PlayerRef, TalkingDistance())
		if who && who != last && who != PlayerRef
			Meet(who)
			last = who
		endif
		tries += 1
	endwhile
EndFunction

Function Meet(Actor who)
	if who.IsDead() || who.IsHostileToActor(PlayerRef)
		return
	endif
	if who.GetRace() == KhajiitRace
		Khajiit = true
	elseif who.IsInFaction(MerchantFaction)
		Merchant = true
	endif

	ActorBase person = who.GetActorBase()
	int i = Owners.Find(person)
	if i >= 0
		OwnerHere[i / 2] = true
	endif
	i = Stewards.Find(person)
	if i >= 0
		LandSellerHere[i / 2] = true
	endif

	if who.IsInFaction(JarlFaction)
		Jarl = true
		int hold = HoldFactions.Find(who.GetCrimeFaction())
		if hold >= 0 && hold < 4
			LandSellerHere[hold] = true
		endif
		if IsTrustedBy(who, hold)
			TrustedJarl = true
		endif
	endif
EndFunction

; A jarl trusts you if they count you as a friend, or you've done the work
; that leads to becoming thane of their hold.
bool Function IsTrustedBy(Actor who, int hold)
	if who.GetRelationshipRank(PlayerRef) >= 1
		return true
	endif
	if hold < 0
		return false
	endif
	; Whiterun's axe is the reward for Dragon Rising
	if hold == 0 && DragonRising && DragonRising.IsCompleted()
		return true
	endif
	Quest thane = ThaneQuests[hold]
	if !thane
		return false
	endif
	return thane.IsCompleted() || thane.GetStageDone(10) || thane.GetStageDone(20) || thane.GetStageDone(25)
EndFunction

bool Function KhajiitNear()
	return Khajiit
EndFunction

bool Function MerchantNear()
	return Merchant
EndFunction

bool Function JarlNear()
	return Jarl
EndFunction

bool Function TrustedJarlNear()
	return TrustedJarl
EndFunction

bool Function OwnerNear(int business)
	return OwnerHere && OwnerHere[business]
EndFunction

bool Function LandSellerNear(int plot)
	if !LandSellerHere
		return false
	endif
	; Plots: Plains Farm, Timber Lot, Honey Orchard, Stone Quarry, Vineyard
	if plot <= 1
		return LandSellerHere[0]
	elseif plot == 2
		return LandSellerHere[3]
	elseif plot == 3
		return LandSellerHere[1]
	endif
	return LandSellerHere[2]
EndFunction
