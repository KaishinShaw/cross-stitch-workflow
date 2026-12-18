# SPDX-License-Identifier: GPL-2.0-or-later
cmake_minimum_required(VERSION 3.24)
project(CrossStitchWorkflow LANGUAGES CXX)
set(CMAKE_CXX_STANDARD 20)
set(CMAKE_AUTOMOC ON)
find_package(ECM 6.0 REQUIRED NO_MODULE)
set(CMAKE_MODULE_PATH ${ECM_MODULE_PATH})
find_package(Qt6 REQUIRED COMPONENTS Test Xml PrintSupport Widgets)
find_package(KF6 REQUIRED COMPONENTS Config I18n WidgetsAddons GuiAddons XmlGui KIO TextWidgets)
find_package(PkgConfig REQUIRED)
pkg_check_modules(MAGICK REQUIRED IMPORTED_TARGET Magick++)
include(FetchContent)
FetchContent_Declare(kxs
  URL https://codeload.github.com/KDE/kxstitch/tar.gz/8f129c0830255cf840b8fc0a5f53e597f5c6a90b
  URL_HASH SHA256=c753a6c226d4b5d7aeb4ff61f052e73026bc044a96466aab25c5b211c790d056
  SOURCE_SUBDIR unused)
FetchContent_MakeAvailable(kxs)
set(parts BackgroundImage BackgroundImages Document DocumentFloss DocumentPalette
    Element Exceptions Floss FlossScheme Layer Layers Page Pattern PrinterConfiguration
    Renderer SchemeManager Stitch StitchData Symbol SymbolLibrary SymbolListWidget SymbolManager)
foreach(part IN LISTS parts)
  list(APPEND KX_PARTS "${kxs_SOURCE_DIR}/src/${part}.cpp")
endforeach()
kconfig_add_kcfg_files(KX_PARTS "${kxs_SOURCE_DIR}/configuration.kcfgc")
add_library(stock STATIC ${KX_PARTS})
target_include_directories(stock PUBLIC "${kxs_SOURCE_DIR}/src" "${CMAKE_BINARY_DIR}")
target_link_libraries(stock PUBLIC Qt6::Widgets Qt6::Xml Qt6::PrintSupport KF6::ConfigGui
  KF6::WidgetsAddons KF6::I18n KF6::GuiAddons KF6::XmlGui KF6::KIOFileWidgets
  KF6::TextWidgets PkgConfig::MAGICK)
file(COPY "${kxs_SOURCE_DIR}/schemes/dmc.xml" DESTINATION share/kxstitch/schemes)
file(COPY "${kxs_SOURCE_DIR}/symbols/kxstitch.sym" DESTINATION share/kxstitch/symbols)
set(CMAKE_RUNTIME_OUTPUT_DIRECTORY "${CMAKE_BINARY_DIR}/bin")
add_executable(csw-native native/kxstitch/main.cpp)
target_link_libraries(csw-native PRIVATE stock)
include(CTest)
if(BUILD_TESTING)
  add_executable(stock-edit tests/native/edit.cpp)
  target_link_libraries(stock-edit PRIVATE stock)
  add_executable(stock-reader tests/native/reader.cpp)
  target_link_libraries(stock-reader PRIVATE stock Qt6::Test)
  add_test(NAME workflow COMMAND /usr/bin/python3 -m unittest discover -v WORKING_DIRECTORY "${CMAKE_SOURCE_DIR}")
  set_tests_properties(workflow PROPERTIES ENVIRONMENT
    "CSW_BUILD=${CMAKE_BINARY_DIR};CSW_READER=$<TARGET_FILE:stock-reader>;PYTHONPATH=${CMAKE_SOURCE_DIR}/src;QT_QPA_PLATFORM=offscreen;XDG_DATA_HOME=${CMAKE_BINARY_DIR}/share;XDG_CONFIG_HOME=${CMAKE_BINARY_DIR}/test-config")
endif()
