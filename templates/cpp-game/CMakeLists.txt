cmake_minimum_required(VERSION 3.20)
project(my_game_logic CXX)
set(CMAKE_CXX_STANDARD 20)
set(CMAKE_CXX_STANDARD_REQUIRED ON)

# Local syntax/type check of developer logic against the SDK headers.
# The shipped module is produced by the platform's restricted sandbox
# pipeline (Studio), never as a native DLL/SO inside the package.
# Point GV_SDK_DIR at a GameVerse-SDK checkout or installed prefix.
if(NOT DEFINED GV_SDK_DIR)
  set(GV_SDK_DIR "${CMAKE_CURRENT_SOURCE_DIR}/../GameVerse-SDK")
endif()
add_library(my_game_logic OBJECT main.cpp)
target_include_directories(my_game_logic PRIVATE "${GV_SDK_DIR}/include")
