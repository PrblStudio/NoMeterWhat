// SPDX-License-Identifier: AGPL-3.0-only
// Copyright (c) 2026 Prbl Studio
#pragma once

#include <atomic>
#include <juce_audio_processors/juce_audio_processors.h>
#include "SharedAudioWriter.h"

// Effect: audio passes through unchanged, and a copy is sent to NoMeterWhat.
class NMWSenderProcessor : public juce::AudioProcessor
{
public:
    NMWSenderProcessor();
    ~NMWSenderProcessor() override;

    void prepareToPlay (double sampleRate, int samplesPerBlock) override;
    void releaseResources() override;
    bool isBusesLayoutSupported (const BusesLayout& layouts) const override;
    void processBlock (juce::AudioBuffer<float>&, juce::MidiBuffer&) override;

    juce::AudioProcessorEditor* createEditor() override;
    bool hasEditor() const override { return true; }

    const juce::String getName() const override { return "NMW Sender"; }
    bool acceptsMidi() const override { return false; }
    bool producesMidi() const override { return false; }
    bool isMidiEffect() const override { return false; }
    double getTailLengthSeconds() const override { return 0.0; }

    int getNumPrograms() override { return 1; }
    int getCurrentProgram() override { return 0; }
    void setCurrentProgram (int) override {}
    const juce::String getProgramName (int) override { return {}; }
    void changeProgramName (int, const juce::String&) override {}

    void getStateInformation (juce::MemoryBlock&) override {}
    void setStateInformation (const void*, int) override {}

    // For the editor: 0 = no audio yet, 1 = sending, 2 = standby (another instance is sending)
    int getStatus() const;

private:
    bool tryBecomeOwner();
    void releaseOwnership();

    SharedAudioWriter writer;
    std::atomic<double> rate { 44100.0 };
    std::atomic<bool> isOwner { false };
    std::atomic<juce::uint32> lastBlockMs { 0 };

    JUCE_DECLARE_NON_COPYABLE_WITH_LEAK_DETECTOR (NMWSenderProcessor)
};
