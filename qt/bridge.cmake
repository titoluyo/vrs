# El puente CXX y los objetos de Widgets deben usar el mismo destino y ABI.
set(out "${CMAKE_BINARY_DIR}/cargo")
set(cargo_env "CARGO_TARGET_DIR=${out}")
set(cargo_args)
set(artifacts "${out}")
if(MINGW AND CMAKE_CROSSCOMPILING)
    if(NOT CMAKE_SYSTEM_PROCESSOR MATCHES "^(AMD64|amd64|x86_64)$" OR NOT CMAKE_SIZEOF_VOID_P EQUAL 8)
        message(FATAL_ERROR "La comprobación con MinGW requiere un destino Windows x86_64")
    endif()
    set(triple "x86_64-pc-windows-gnu")
    list(APPEND cargo_args --target "${triple}")
    list(APPEND cargo_env
        "CXX_x86_64_pc_windows_gnu=${CMAKE_CXX_COMPILER}"
        "AR_x86_64_pc_windows_gnu=${CMAKE_AR}")
    set(artifacts "${out}/${triple}")
endif()

set(archive "${artifacts}/release/${CMAKE_STATIC_LIBRARY_PREFIX}vrs_qt_bridge${CMAKE_STATIC_LIBRARY_SUFFIX}")
add_custom_target(bridge
    COMMAND ${CMAKE_COMMAND} -E env ${cargo_env}
        cargo build --release --locked -p vrs-qt-bridge ${cargo_args}
    WORKING_DIRECTORY "${CMAKE_CURRENT_SOURCE_DIR}/.."
    BYPRODUCTS "${archive}" "${out}/cxxbridge/vrs-qt-bridge/src/lib.rs.h"
    VERBATIM)

add_library(vrs-bridge INTERFACE)
add_dependencies(vrs-bridge bridge)
target_include_directories(vrs-bridge INTERFACE "${out}/cxxbridge")
target_link_libraries(vrs-bridge INTERFACE "${archive}" ${CMAKE_DL_LIBS})
if(WIN32)
    target_link_libraries(vrs-bridge INTERFACE ws2_32 userenv bcrypt ntdll advapi32 kernel32 synchronization dbghelp)
elseif(APPLE)
    target_link_libraries(vrs-bridge INTERFACE "-framework Security" "-framework CoreFoundation")
endif()
