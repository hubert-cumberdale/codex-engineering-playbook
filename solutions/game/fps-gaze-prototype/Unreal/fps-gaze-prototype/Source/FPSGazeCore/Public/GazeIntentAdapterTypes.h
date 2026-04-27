#pragma once

#include "CoreMinimal.h"
#include "GazeIntentAdapterTypes.generated.h"

UENUM(BlueprintType)
enum class EGazeAdapterReticleMode : uint8
{
    Default = 0,
    UI = 1,
    World = 2,
};

USTRUCT(BlueprintType)
struct FGazeAdapterIntentState
{
    GENERATED_BODY()

    UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Gaze|Adapter")
    FString AimIntentTargetId;

    UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Gaze|Adapter")
    FString InteractIntentTargetId;

    UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Gaze|Adapter")
    FString UIFocusZoneId;

    UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Gaze|Adapter")
    FString ReasonCode;

    UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Gaze|Adapter")
    FString TieBreak;
};

USTRUCT(BlueprintType)
struct FGazeAdapterOutput
{
    GENERATED_BODY()

    UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Gaze|Adapter")
    FString AimTargetId;

    UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Gaze|Adapter")
    FString HighlightTargetId;

    UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Gaze|Adapter")
    FString UIFocusZoneId;

    UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Gaze|Adapter")
    EGazeAdapterReticleMode ReticleMode = EGazeAdapterReticleMode::Default;

    UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Gaze|Adapter")
    float AimBlendWeight = 0.0f;

    UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Gaze|Adapter")
    bool bInteractionConfirmEnabled = false;

    UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Gaze|Adapter")
    FString HudVisibilityState = TEXT("standard");

    UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Gaze|Adapter")
    bool bCriticalHudVisible = true;

    UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Gaze|Adapter")
    float CameraYawBiasDegrees = 0.0f;

    UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Gaze|Adapter")
    float CameraPitchBiasDegrees = 0.0f;

    UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Gaze|Adapter")
    FString TieBreak;

    UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Gaze|Adapter")
    FString ReasonCode;
};
