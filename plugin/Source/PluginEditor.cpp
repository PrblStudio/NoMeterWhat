// SPDX-License-Identifier: AGPL-3.0-only
// Copyright (c) 2026 Prbl Studio
#include "PluginEditor.h"

NMWSenderEditor::NMWSenderEditor (NMWSenderProcessor& p)
    : AudioProcessorEditor (&p), proc (p)
{
    setSize (260, 90);
    startTimerHz (4);
}

NMWSenderEditor::~NMWSenderEditor()
{
    stopTimer();
}

void NMWSenderEditor::timerCallback()
{
    const int s = proc.getStatus();
    if (s != shownStatus)
    {
        shownStatus = s;
        repaint();
    }
}

void NMWSenderEditor::paint (juce::Graphics& g)
{
    g.fillAll (juce::Colour (0xff140a1e));

    g.setColour (juce::Colour (0xffd8d0e4));
    g.setFont (juce::FontOptions (16.0f, juce::Font::bold));
    g.drawText ("NMW Sender", getLocalBounds().removeFromTop (40), juce::Justification::centred);

    juce::String text;
    juce::Colour dot = juce::Colour (0xff847a96);
    switch (proc.getStatus())
    {
        case 1:  text = "Sending to NMW"; dot = juce::Colour (0xff4dd47a); break;
        case 2:  text = "Standby (another instance is sending)"; dot = juce::Colour (0xfffca50a); break;
        default: text = "Waiting for audio..."; break;
    }
    auto area = getLocalBounds().withTrimmedTop (44).reduced (12, 0);
    g.setColour (dot);
    g.fillEllipse ((float) area.getX(), (float) area.getY() + 8.0f, 10.0f, 10.0f);
    g.setColour (juce::Colour (0xffd8d0e4));
    g.setFont (juce::FontOptions (13.0f));
    g.drawText (text, area.withTrimmedLeft (18).withHeight (26), juce::Justification::centredLeft);
}
