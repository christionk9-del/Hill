Scriptname Actor extends ObjectReference Hidden
bool Function AddSpell(Spell akSpell, bool abVerbose = true) native
bool Function IsInCombat() native
bool Function IsOnMount() native
Function StartCombat(Actor akTarget) native
bool Function IsDead() native
bool Function IsHostileToActor(Actor akActor) native
bool Function IsInFaction(Faction akFaction) native
int Function GetRelationshipRank(Actor akOther) native
Faction Function GetCrimeFaction() native
Race Function GetRace() native
ActorBase Function GetActorBase() native
int Function GetLevel() native
Function AddPerk(Perk akPerk) native
Function RemovePerk(Perk akPerk) native
bool Function HasPerk(Perk akPerk) native
bool Function IsGuard() native
bool Function IsSneaking() native
Function SetLookAt(ObjectReference akTarget, bool abPathingLookAt = false) native
Function ClearLookAt() native
