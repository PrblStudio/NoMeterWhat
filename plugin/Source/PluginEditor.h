// SPDX-License-Identifier: AGPL-3.0-only
// Copyright (c) 2026 Prbl Studio
#pragma once

#include "PluginProcessor.h"

class NMWSenderEditor : public juce::AudioProcessorEditor, private juce::Timer
{
public:
    explicit NMWSenderEditor (NMWSenderProcessor&);
    ~NMWSenderEditor() override;

    void paint (juce::Graphics&) override;

private:
    void timerCallback() override;

    NMWSenderProcessor& proc;
    int shownStatus = -1;

    JUCE_DECLARE_NON_COPYABLE_WITH_LEAK_DETECTOR (NMWSenderEditor)
};
