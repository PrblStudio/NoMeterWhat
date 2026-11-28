cmake_minimum_required(VERSION 3.22)

# 把 C++ 執行階段直接包進插件，使用者電腦不用另外安裝 VC++ 可轉散發套件
set(CMAKE_MSVC_RUNTIME_LIBRARY "MultiThreaded$<$<CONFIG:Debug>:Debug>")

# macOS: universal binary (Apple Silicon + Intel)
if(APPLE)
  set(CMAKE_OSX_ARCHITECTURES "arm64;x86_64" CACHE STRING "")
  set(CMAKE_OSX_DEPLOYMENT_TARGET "10.13" CACHE STRING "")
  set(NMW_FORMATS VST3 AU)
else()
  set(NMW_FORMATS VST3)
endif()

project(NMWSender VERSION 0.1.0)

include(FetchContent)
FetchContent_Declare(JUCE
    URL https://github.com/juce-framework/JUCE/archive/refs/tags/8.0.4.zip
    DOWNLOAD_EXTRACT_TIMESTAMP TRUE)
FetchContent_MakeAvailable(JUCE)

juce_add_plugin(NMWSender
    COMPANY_NAME "Prbl Studio"
    PLUGIN_MANUFACTURER_CODE PrbL
    PLUGIN_CODE NmwS
    FORMATS ${NMW_FORMATS}
    IS_SYNTH FALSE
    NEEDS_MIDI_INPUT FALSE
    NEEDS_MIDI_OUTPUT FALSE
    COPY_PLUGIN_AFTER_BUILD FALSE
    VST3_CATEGORIES Fx Analyzer
    PRODUCT_NAME "NMWSender"
    PLUGIN_NAME "NMW Sender")

target_sources(NMWSender PRIVATE
    Source/PluginProcessor.cpp
    Source/PluginEditor.cpp)

target_compile_options(NMWSender PRIVATE $<$<CXX_COMPILER_ID:MSVC>:/utf-8>)

target_compile_definitions(NMWSender PUBLIC
    JUCE_WEB_BROWSER=0
    JUCE_USE_CURL=0
    JUCE_VST3_CAN_REPLACE_VST2=0)

target_link_libraries(NMWSender
    PRIVATE juce::juce_audio_utils
    PUBLIC juce::juce_recommended_config_flags
           juce::juce_recommended_warning_flags)
