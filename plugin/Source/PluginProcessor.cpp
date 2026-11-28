// SPDX-License-Identifier: AGPL-3.0-only
// Copyright (c) 2026 Prbl Studio
#include "PluginProcessor.h"
#include "PluginEditor.h"

namespace
{
    // Several instances may be loaded in one host, but there is only one shared memory block:
    // only one instance may write at a time.
    // If the owner has not processed audio for 1 second (e.g. its track is muted), another instance may take over.
    std::atomic<const void*> gOwner { nullptr };
    std::atomic<juce::uint32> gOwnerTick { 0 };
}

NMWSenderProcessor::NMWSenderProcessor()
    : AudioProcessor (BusesProperties()
                          .withInput  ("Input",  juce::AudioChannelSet::stereo(), true)
                          .withOutput ("Output", juce::AudioChannelSet::stereo(), true))
{
}

NMWSenderProcessor::~NMWSenderProcessor()
{
    releaseOwnership();
}

bool NMWSenderProcessor::tryBecomeOwner()
{
    const juce::uint32 now = juce::Time::getMillisecondCounter();
    const void* me = this;
    const void* cur = gOwner.load (std::memory_order_acquire);

    if (cur == me)
    {
        gOwnerTick.store (now, std::memory_order_release);
        return true;
    }

    const bool stale = cur != nullptr && (now - gOwnerTick.load (std::memory_order_acquire)) > 1000u;
    if (cur == nullptr || stale)
    {
        if (gOwner.compare_exchange_strong (cur, me, std::memory_order_acq_rel))
        {
            gOwnerTick.store (now, std::memory_order_release);
            writer.begin ((uint32_t) rate.load());       // new owner: rewrite the header, reset write_pos
            return true;
        }
    }
    return false;
}

void NMWSenderProcessor::releaseOwnership()
{
    const void* me = this;
    gOwner.compare_exchange_strong (me, nullptr, std::memory_order_acq_rel);
    isOwner.store (false);
}

void NMWSenderProcessor::prepareToPlay (double sampleRate, int)
{
    rate.store (sampleRate);
    writer.open();                                       // not the audio thread, safe to open here
    if (isOwner.load())
        writer.setSampleRate ((uint32_t) sampleRate);
}

void NMWSenderProcessor::releaseResources()
{
    releaseOwnership();
}

bool NMWSenderProcessor::isBusesLayoutSupported (const BusesLayout& layouts) const
{
    const auto& out = layouts.getMainOutputChannelSet();
    if (out != juce::AudioChannelSet::mono() && out != juce::AudioChannelSet::stereo())
        return false;
    return out == layouts.getMainInputChannelSet();
}

void NMWSenderProcessor::processBlock (juce::AudioBuffer<float>& buffer, juce::MidiBuffer&)
{
    juce::ScopedNoDenormals noDenormals;

    const int n = buffer.getNumSamples();
    const int channels = buffer.getNumChannels();
    lastBlockMs.store (juce::Time::getMillisecondCounter());

    if (n <= 0 || channels <= 0 || ! writer.isOpen())
        return;

    const bool owner = tryBecomeOwner();
    isOwner.store (owner);
    if (! owner)
        return;

    const float* l = buffer.getReadPointer (0);
    const float* r = channels > 1 ? buffer.getReadPointer (1) : l;
    writer.write (l, r, n);                              // read only: the audio itself is never modified
}

int NMWSenderProcessor::getStatus() const
{
    const juce::uint32 now = juce::Time::getMillisecondCounter();
    if (now - lastBlockMs.load() > 1000u)
        return 0;
    return isOwner.load() ? 1 : 2;
}

juce::AudioProcessorEditor* NMWSenderProcessor::createEditor()
{
    return new NMWSenderEditor (*this);
}

// entry point required by JUCE
juce::AudioProcessor* JUCE_CALLTYPE createPluginFilter()
{
    return new NMWSenderProcessor();
}
