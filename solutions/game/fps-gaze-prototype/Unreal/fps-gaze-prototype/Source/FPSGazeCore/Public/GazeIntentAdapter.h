#pragma once

#include "CoreMinimal.h"
#include "GazeIntentAdapterTypes.h"
#include "GazeIntentTypes.h"

class FPSGAZECORE_API FGazeIntentAdapter
{
public:
    static FGazeAdapterIntentState BuildIntentState(
        const FGazeIntentOutput& ResolvedIntent,
        const FString& ReasonCode,
        const FString& TieBreak
    );

    static FGazeAdapterOutput BuildApplyDescriptor(const FGazeAdapterIntentState& IntentState);

    void UpdateCurrentIntent(const FGazeAdapterIntentState& IntentState);

    FGazeAdapterIntentState GetCurrentIntent() const;

    FGazeAdapterOutput GetCurrentApplyDescriptor() const;

private:
    FGazeAdapterIntentState LastIntent;
    bool bHasLastIntent = false;
};
