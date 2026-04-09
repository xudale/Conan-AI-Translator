cmake_minimum_required(VERSION 3.16)

include($ENV{IDF_PATH}/tools/cmake/project.cmake)
project(butterfly_ai_voice_transformer)

spiffs_create_partition_image(storage spiffs FLASH_IN_PROJECT)
