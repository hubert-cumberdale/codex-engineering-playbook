#include "GazeIntentAdapter.h"

namespace
{
constexpr float GazeAimBlendLimit = 0.18f;
constexpr float GazeCameraYawLimitDegrees = 0.35f;
constexpr float GazeCameraPitchLimitDegrees = 0.08f;

FString ToAimTargetId(const FAimIntentTarget& Target)
{
    if (Target.Kind == EAimIntentTargetKind::ActorId)
    {
        return Target.ActorId;
    }
    return FString();
}

FString ToInteractTargetId(const FInteractIntentTarget& Target)
{
    if (Target.Kind == EInteractIntentTargetKind::ActorId || Target.Kind == EInteractIntentTargetKind::UiElement)
    {
        return Target.ReferenceId;
    }
    return FString();
}

FString ResolveHudVisibilityState(const FString& UIFocusZoneId)
{
    if (UIFocusZoneId == TEXT("HUD.CenterReticle"))
    {
        return TEXT("reticle_focus");
    }

    if (UIFocusZoneId == TEXT("HUD.NavBar"))
    {
        return TEXT("navigation_focus");
    }

    if (!UIFocusZoneId.IsEmpty())
    {
        return TEXT("hud_focus");
    }

    return TEXT("standard");
}

} // namespace

FGazeAdapterIntentState FGazeIntentAdapter::BuildIntentState(
    const FGazeIntentOutput& ResolvedIntent,
    const FString& ReasonCode,
    const FString& TieBreak
)
{
    FGazeAdapterIntentState IntentState;
    IntentState.AimIntentTargetId = ToAimTargetId(ResolvedIntent.AimIntentTarget);
    IntentState.InteractIntentTargetId = ToInteractTargetId(ResolvedIntent.InteractIntentTarget);
    IntentState.UIFocusZoneId = ResolvedIntent.UIFocusZone;
    IntentState.ReasonCode = ReasonCode;
    IntentState.TieBreak = TieBreak;
    return IntentState;
}

FGazeAdapterOutput FGazeIntentAdapter::BuildApplyDescriptor(const FGazeAdapterIntentState& IntentState)
{
    FGazeAdapterOutput Output;
    Output.ReasonCode = IntentState.ReasonCode;
    Output.TieBreak = IntentState.TieBreak;
    Output.HudVisibilityState = ResolveHudVisibilityState(IntentState.UIFocusZoneId);
    Output.bCriticalHudVisible = true;

    const bool bUiActive = !IntentState.UIFocusZoneId.IsEmpty();
    const bool bAimActive = !IntentState.AimIntentTargetId.IsEmpty() && !bUiActive;
    const bool bInteractActive = !IntentState.InteractIntentTargetId.IsEmpty() && !bUiActive;
    if (bAimActive)
    {
        Output.AimTargetId = IntentState.AimIntentTargetId;
        Output.AimBlendWeight = GazeAimBlendLimit;
        Output.CameraYawBiasDegrees = GazeCameraYawLimitDegrees;
        Output.CameraPitchBiasDegrees = GazeCameraPitchLimitDegrees;
    }
    Output.bInteractionConfirmEnabled = bInteractActive;

    if (!IntentState.UIFocusZoneId.IsEmpty())
    {
        Output.UIFocusZoneId = IntentState.UIFocusZoneId;
        Output.HighlightTargetId.Empty();
        Output.ReticleMode = EGazeAdapterReticleMode::UI;
        return Output;
    }

    if (!IntentState.InteractIntentTargetId.IsEmpty())
    {
        Output.UIFocusZoneId.Empty();
        Output.HighlightTargetId = IntentState.InteractIntentTargetId;
        Output.ReticleMode = EGazeAdapterReticleMode::World;
        return Output;
    }

    if (!IntentState.AimIntentTargetId.IsEmpty())
    {
        Output.UIFocusZoneId.Empty();
        Output.HighlightTargetId = IntentState.AimIntentTargetId;
        Output.ReticleMode = EGazeAdapterReticleMode::World;
        return Output;
    }

    Output.UIFocusZoneId.Empty();
    Output.HighlightTargetId.Empty();
    Output.ReticleMode = EGazeAdapterReticleMode::Default;
    return Output;
}

void FGazeIntentAdapter::UpdateCurrentIntent(const FGazeAdapterIntentState& IntentState)
{
    LastIntent = IntentState;
    bHasLastIntent = true;
}

FGazeAdapterIntentState FGazeIntentAdapter::GetCurrentIntent() const
{
    return bHasLastIntent ? LastIntent : FGazeAdapterIntentState();
}

FGazeAdapterOutput FGazeIntentAdapter::GetCurrentApplyDescriptor() const
{
    const FGazeAdapterIntentState Current = GetCurrentIntent();
    return BuildApplyDescriptor(Current);
}
