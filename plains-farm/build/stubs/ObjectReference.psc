Scriptname ObjectReference extends Form Hidden
Function AddItem(Form akItemToAdd, int aiCount = 1, bool abSilent = false) native
Function RemoveItem(Form akItemToRemove, int aiCount = 1, bool abSilent = false, ObjectReference akOtherContainer = None) native
int Function GetItemCount(Form akItem) native
float Function GetAngleZ() native
Cell Function GetParentCell() native
bool Function Is3DLoaded() native
Function Disable(bool abFadeOut = false) native
Function Delete() native
Function MoveTo(ObjectReference akTarget, float afXOffset = 0.0, float afYOffset = 0.0, float afZOffset = 0.0, bool abMatchRotation = true) native
Actor Function PlaceActorAtMe(ActorBase akActorToPlace, int aiLevelMod = 4, EncounterZone akZone = None) native
Function Enable(bool abFadeIn = false) native
bool Function IsDisabled() native
float Function GetDistance(ObjectReference akOther) native
