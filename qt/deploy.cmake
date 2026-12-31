# El paquete de Linux consume la instalación dinámica de la distribución.
# macOS usa macdeployqt. Windows instala los binarios del SDK seleccionado.
include(GNUInstallDirs)
if(APPLE)
    # Las referencias @rpath del ejecutable se resuelven antes de cargar Qt.
    # Conservar la ruta del SDK solo durante la compilación y las pruebas.
    set_target_properties(vrs-qt PROPERTIES
        MACOSX_BUNDLE TRUE
        MACOSX_BUNDLE_BUNDLE_NAME VRS
        INSTALL_RPATH "@executable_path/../Frameworks")
elseif(WIN32)
    set_target_properties(vrs-qt PROPERTIES WIN32_EXECUTABLE TRUE)
endif()

install(TARGETS vrs-qt
    BUNDLE DESTINATION .
    RUNTIME DESTINATION "${CMAKE_INSTALL_BINDIR}")
if(WIN32 AND (MSVC OR (MINGW AND CMAKE_CROSSCOMPILING)))
    # La misma selección de módulos para Visual Studio y el ensayo cruzado.
    # Las rutas se resuelven en la configuración elegida por cmake --install.
    install(IMPORTED_RUNTIME_ARTIFACTS Qt6::Core Qt6::Gui Qt6::Widgets
        RUNTIME DESTINATION "${CMAKE_INSTALL_BINDIR}")
    install(FILES "$<TARGET_FILE:Qt6::QWindowsIntegrationPlugin>"
        DESTINATION "${CMAKE_INSTALL_BINDIR}/platforms")
    install(FILES "${CMAKE_CURRENT_LIST_DIR}/windows/qt.conf" DESTINATION "${CMAKE_INSTALL_BINDIR}")
elseif(APPLE OR WIN32)
    qt_generate_deploy_app_script(TARGET vrs-qt OUTPUT_SCRIPT deploy_script)
    install(SCRIPT "${deploy_script}")
endif()

if(MINGW AND CMAKE_CROSSCOMPILING)
    # Solo para el ensayo interno en Linux con GCC x64 POSIX.
    # Evitar que la hora de enlace cambie la cabecera PE y su suma de comprobación.
    target_link_options(vrs-qt PRIVATE "LINKER:--no-insert-timestamp")
    foreach(dll IN ITEMS libgcc_s_seh-1.dll libstdc++-6.dll libwinpthread-1.dll)
        execute_process(COMMAND "${CMAKE_CXX_COMPILER}" "-print-file-name=${dll}"
            OUTPUT_VARIABLE runtime OUTPUT_STRIP_TRAILING_WHITESPACE COMMAND_ERROR_IS_FATAL ANY)
        if(NOT IS_ABSOLUTE "${runtime}" OR NOT EXISTS "${runtime}")
            message(FATAL_ERROR "MinGW x64 POSIX no encontró ${dll}")
        endif()
        install(FILES "${runtime}" DESTINATION "${CMAKE_INSTALL_BINDIR}")
    endforeach()
endif()
