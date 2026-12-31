use std::time::{Duration, Instant};
use vrs_commands::{
    Action::*, BINDINGS, Focus::*, Key, ListKind, ListSelection, Platform, Resolution::*, Resolver,
    Stroke, filtered,
};
use vrs_editor::{Command, Target};

const SYSTEMS: [Platform; 3] = [Platform::Linux, Platform::Windows, Platform::MacOS];

fn shift(stroke: Stroke) -> Stroke {
    Stroke {
        shift: true,
        ..stroke
    }
}

#[test]
fn primary_zero_focuses_the_current_sidebar_without_intercepting_composition() {
    for platform in SYSTEMS {
        let mut resolver = Resolver::new(platform);
        let key = platform.primary(Key::Num0);
        let now = Instant::now();
        for focus in [
            Editor,
            EditorWithSearch,
            Explorer,
            SearchField,
            vrs_commands::Focus::Extensions,
            PanelBody,
        ] {
            assert_eq!(resolver.press(focus, key, now, 1), Dispatch(FocusSide));
        }
        for focus in [Composing, Blocked, TabSwitcher] {
            assert_eq!(resolver.press(focus, key, now, 1), Ignored);
        }
        assert_eq!(
            resolver.press(Editor, platform.primary(Key::K), now, 1),
            Waiting
        );
        assert_ne!(resolver.press(Editor, key, now, 1), Dispatch(FocusSide));
    }
}

#[test]
fn shift_delete_cuts_only_in_the_linux_and_windows_editor() {
    let now = Instant::now();
    let delete = Stroke::plain(Key::Delete);
    let cut = shift(delete);
    for platform in SYSTEMS {
        let mut resolver = Resolver::new(platform);
        for focus in [Editor, EditorWithSearch] {
            let forward = Edit(Command::Delete { backward: false });
            assert_eq!(resolver.press(focus, delete, now, 1), forward);
            let expected = if platform == Platform::MacOS {
                forward
            } else {
                Cut
            };
            assert_eq!(resolver.press(focus, cut, now, 1), expected);
            assert_eq!(
                resolver.press(focus, shift(Stroke::plain(Key::Backspace)), now, 1),
                Edit(Command::Delete { backward: true })
            );
            for other in [
                Stroke { ctrl: true, ..cut },
                Stroke { alt: true, ..cut },
                Stroke { meta: true, ..cut },
            ] {
                assert_eq!(resolver.press(focus, other, now, 1), Ignored);
            }
            assert_eq!(
                resolver.press(focus, platform.primary(Key::K), now, 1),
                Waiting
            );
            assert_eq!(resolver.press(focus, cut, now, 1), Cancelled);
        }
        for focus in [
            Blocked,
            Composing,
            Explorer,
            PanelBody,
            vrs_commands::Focus::Extensions,
            SearchField,
            TabSwitcher,
        ] {
            assert_eq!(resolver.press(focus, cut, now, 1), Ignored);
        }
    }
}

#[test]
fn only_option_can_type_with_alt_after_altgr_normalization() {
    for platform in SYSTEMS {
        let plain = Stroke::plain(Key::Num2);
        let alt = Stroke { alt: true, ..plain };
        assert!(plain.allows_text(platform));
        assert!(shift(plain).allows_text(platform));
        assert_eq!(alt.allows_text(platform), platform == Platform::MacOS);
        assert!(!Stroke { ctrl: true, ..alt }.allows_text(platform));
        assert!(!Stroke { meta: true, ..alt }.allows_text(platform));
        assert!(!platform.primary(Key::Num2).allows_text(platform));
    }
}

#[test]
fn registry_has_unique_ids_and_shortcuts() {
    assert_eq!(filtered("como guardar")[0].action(), SaveAs);
    assert!(filtered("no-existe").is_empty());
    assert_eq!(filtered("workbench.action.splitEditor")[0].action(), Split);
    for (i, binding) in BINDINGS.iter().enumerate() {
        for other in BINDINGS.iter().skip(i + 1) {
            assert_ne!(binding.action().id(), other.action().id());
            for system in SYSTEMS {
                assert_ne!(binding.shortcut(system), other.shortcut(system));
            }
        }
    }
}

#[test]
fn closing_the_window_is_distinct_from_closing_a_tab() {
    assert_eq!(
        filtered("workbench.action.closeWindow")[0].action(),
        CloseWindow
    );
    for system in SYSTEMS {
        let mut resolver = Resolver::new(system);
        let now = Instant::now();
        let w = system.primary(Key::W);
        assert_eq!(resolver.press(Editor, w, now, 1), Dispatch(Close));
        assert_eq!(
            resolver.press(Editor, shift(w), now, 1),
            Dispatch(CloseWindow)
        );
        for focus in [Composing, Blocked] {
            assert_eq!(resolver.press(focus, shift(w), now, 1), Ignored);
        }
    }
}

#[test]
fn p04_quick_open_cancel_confirm_and_palette() {
    for system in SYSTEMS {
        let mut resolver = Resolver::new(system);
        let now = Instant::now();
        let primary = if system == Platform::MacOS {
            Stroke {
                meta: true,
                ..Stroke::plain(Key::P)
            }
        } else {
            Stroke::control(Key::P)
        };
        let mut list = ListSelection::default();
        for key in [Key::Escape, Key::Enter] {
            assert_eq!(resolver.press(Editor, primary, now, 1), Dispatch(QuickOpen));
            let result = list.update(ListKind::Picker, 1, true, [key]);
            assert_eq!(result.cancelled(), key == Key::Escape);
            assert_eq!(result.chosen(), (key == Key::Enter).then_some(0));
        }
        for stroke in [shift(primary), Stroke::plain(Key::F1)] {
            assert_eq!(resolver.press(Editor, stroke, now, 1), Dispatch(Palette));
        }
        let items = filtered("archivo");
        let selected = list.update(
            ListKind::Picker,
            items.len(),
            true,
            [Key::ArrowDown, Key::Enter],
        );
        assert_eq!(selected.chosen().map(|i| items[i].action()), Some(Open));
    }
}

#[test]
fn list_wraps_resets_and_only_completion_accepts_tab() {
    let mut list = ListSelection::default();
    let picker = ListKind::Picker;
    assert_eq!(
        list.update(picker, 3, false, [Key::ArrowUp, Key::Enter])
            .chosen(),
        Some(2)
    );
    assert_eq!(
        list.update(picker, 3, false, [Key::ArrowDown, Key::Tab])
            .chosen(),
        None
    );
    assert_eq!(list.index(), 0);
    assert!(list.update(picker, 3, false, [Key::ArrowUp]).reveal());
    assert_eq!(list.update(picker, 3, true, [Key::Enter]).chosen(), Some(0));
    let empty = list.update(picker, 0, true, [Key::ArrowUp, Key::Enter, Key::Escape]);
    assert!(empty.cancelled());
    assert_eq!(empty.chosen(), None);
    assert_eq!(
        list.update(ListKind::Completion, 1, false, [Key::Tab])
            .chosen(),
        Some(0)
    );
}

#[test]
fn p06_extensions_and_composition_respect_focus() {
    for system in SYSTEMS {
        let mut resolver = Resolver::new(system);
        let now = Instant::now();
        let x = system.primary(Key::X);
        assert_eq!(
            resolver.press(Editor, shift(x), now, 1),
            Dispatch(vrs_commands::Action::Extensions)
        );
        assert_eq!(
            resolver.press(vrs_commands::Focus::Extensions, x, now, 1),
            Ignored
        );
        assert_eq!(
            resolver.press(
                vrs_commands::Focus::Extensions,
                system.primary(Key::Num1),
                now,
                1
            ),
            Dispatch(GroupOne)
        );
        assert_eq!(resolver.press(Editor, x, now, 1), Cut);
        assert_eq!(
            resolver.press(Editor, system.primary(Key::Z), now, 1),
            Dispatch(Undo)
        );
        for focus in [
            Blocked,
            Composing,
            SearchField,
            vrs_commands::Focus::Extensions,
            TabSwitcher,
        ] {
            for stroke in [shift(x), system.primary(Key::S), Stroke::plain(Key::Delete)] {
                assert_eq!(resolver.press(focus, stroke, now, 1), Ignored);
            }
        }
    }
}

#[test]
fn p06_sequence_dispatches_once_or_cancels_without_saving() {
    for system in SYSTEMS {
        let mut resolver = Resolver::new(system);
        let now = Instant::now();
        let k = system.primary(Key::K);
        let s = system.primary(Key::S);
        assert_eq!(resolver.press(Editor, k, now, 1), Waiting);
        assert_eq!(resolver.press(Editor, s, now, 1), Dispatch(Keyboard));
        assert_eq!(resolver.press(Editor, s, now, 1), Dispatch(Save));
        for wrong in [
            Stroke::plain(Key::Escape),
            shift(s),
            system.primary(Key::W),
            system.primary(Key::X),
            Stroke::plain(Key::Enter),
        ] {
            assert_eq!(resolver.press(Editor, k, now, 1), Waiting);
            assert_eq!(resolver.press(Editor, wrong, now, 1), Cancelled);
            assert_eq!(resolver.remaining(Editor, now), None);
        }
        for focus in [Composing, Blocked, SearchField] {
            assert_eq!(resolver.press(Editor, k, now, 1), Waiting);
            assert_eq!(resolver.press(focus, s, now, 1), Ignored);
            assert_eq!(resolver.remaining(Editor, now), None);
        }
        assert_eq!(resolver.press(Editor, k, now, 1), Waiting);
        assert_eq!(
            resolver.remaining(Editor, now + Duration::from_secs(3)),
            Some(Duration::from_secs(1))
        );
        assert_eq!(
            resolver.press(Editor, s, now + Duration::from_secs(4), 1),
            Dispatch(Save)
        );
    }
}

#[test]
fn platform_modifiers_and_labels_agree() {
    for system in SYSTEMS {
        let mut resolver = Resolver::new(system);
        let mut press = |stroke| resolver.press(Editor, stroke, Instant::now(), 1);
        for (key, action) in [(Key::Tab, Next), (Key::G, GoLine), (Key::Space, Complete)] {
            assert_eq!(press(Stroke::control(key)), Dispatch(action));
            if system == Platform::MacOS {
                assert_eq!(press(system.primary(key)), Ignored);
            }
        }
        let open = system.primary(Key::O);
        assert_eq!(press(open), Dispatch(Open));
        assert_eq!(press(shift(open)), Dispatch(Folder));
        assert_eq!(press(Stroke { alt: true, ..open }), Ignored);
        assert_eq!(
            press(Stroke {
                ctrl: true,
                meta: true,
                ..open
            }),
            Ignored
        );
        assert_eq!(press(system.primary(Key::Y)), Dispatch(Redo));
        assert_eq!(press(Stroke::plain(Key::F12)), Dispatch(Definition));
        assert_eq!(press(Stroke::plain(Key::Tab)), Tab);
        assert_eq!(
            press(shift(Stroke::plain(Key::Tab))),
            Edit(Command::Outdent)
        );
        let prefix = if system == Platform::MacOS {
            "⌘"
        } else {
            "Ctrl"
        };
        assert_eq!(
            filtered(Keyboard.id())[0].shortcut(system),
            format!("{prefix}+K {prefix}+S")
        );
    }
}

#[test]
fn search_and_switcher_capture_only_their_own_commands() {
    let mut resolver = Resolver::default();
    let now = Instant::now();
    let f = Platform::current().primary(Key::F);
    assert_eq!(resolver.press(SearchField, f, now, 1), Dispatch(SearchFile));
    assert_eq!(
        resolver.press(SearchField, shift(f), now, 1),
        Dispatch(SearchProject)
    );
    let esc = Stroke::plain(Key::Escape);
    assert_eq!(resolver.press(EditorWithSearch, esc, now, 1), CloseSearch);
    assert_eq!(resolver.press(SearchField, esc, now, 1), CloseSearch);
    assert_eq!(resolver.press(TabSwitcher, esc, now, 1), CancelCycle);
    assert_eq!(
        resolver.press(TabSwitcher, shift(Stroke::control(Key::Tab)), now, 1),
        Dispatch(Previous)
    );
}

#[test]
fn editor_movement_preserves_selection_and_platform() {
    let mut resolver = Resolver::new(Platform::MacOS);
    let now = Instant::now();
    for (key, target) in [
        (shift(Platform::MacOS.primary(Key::ArrowUp)), Target::First),
        (shift(Stroke::control(Key::ArrowRight)), Target::WordRight),
        (shift(Stroke::plain(Key::PageDown)), Target::Rows(24)),
    ] {
        assert_eq!(
            resolver.press(Editor, key, now, 24),
            Edit(Command::Move {
                target,
                extend: true
            })
        );
    }
}

#[test]
fn every_registered_sequence_matches_its_declared_focus() {
    for system in SYSTEMS {
        for binding in BINDINGS {
            for focus in [
                Editor,
                EditorWithSearch,
                SearchField,
                Explorer,
                PanelBody,
                vrs_commands::Focus::Extensions,
                TabSwitcher,
                Composing,
                Blocked,
            ] {
                let mut resolver = Resolver::new(system);
                let now = Instant::now();
                let mut strokes = binding.strokes(system).peekable();
                while let Some(stroke) = strokes.next() {
                    let actual = resolver.press(focus, stroke, now, 1);
                    if !binding.enabled(focus) {
                        // El selector consume Ctrl+Intro para confirmar la pestaña.
                        let expected =
                            if focus == TabSwitcher && stroke == Stroke::control(Key::Enter) {
                                AcceptCycle
                            } else {
                                Ignored
                            };
                        assert_eq!(actual, expected);
                        break;
                    }
                    let expected = if strokes.peek().is_some() {
                        Waiting
                    } else {
                        Dispatch(binding.action())
                    };
                    assert_eq!(actual, expected);
                }
            }
        }
    }
}

#[test]
fn arrows_and_enter_belong_to_the_active_switcher() {
    for platform in SYSTEMS {
        let mut resolver = Resolver::new(platform);
        let now = Instant::now();
        for (key, expected) in [
            (Key::ArrowUp, Dispatch(Previous)),
            (Key::ArrowDown, Dispatch(Next)),
            (Key::Enter, AcceptCycle),
        ] {
            for stroke in [Stroke::plain(key), Stroke::control(key)] {
                assert_eq!(resolver.press(TabSwitcher, stroke, now, 1), expected);
                assert_ne!(resolver.press(Editor, stroke, now, 1), expected);
                assert_eq!(resolver.press(Composing, stroke, now, 1), Ignored);
            }
            assert_eq!(
                resolver.press(TabSwitcher, shift(Stroke::plain(key)), now, 1),
                Ignored
            );
        }
    }
}

#[test]
fn explorer_keeps_navigation_and_text_out_of_the_editor() {
    for system in SYSTEMS {
        let mut resolver = Resolver::new(system);
        let now = Instant::now();
        for key in [
            Key::Enter,
            Key::ArrowDown,
            Key::ArrowLeft,
            Key::Backspace,
            Key::Delete,
        ] {
            assert_eq!(
                resolver.press(Explorer, Stroke::plain(key), now, 1),
                Ignored
            );
        }
        for key in [Key::X, Key::Z, Key::Y, Key::A] {
            assert_eq!(
                resolver.press(Explorer, system.primary(key), now, 1),
                Ignored
            );
        }
        assert_eq!(
            resolver.press(Explorer, Stroke::plain(Key::F1), now, 1),
            Dispatch(Palette)
        );
        assert_eq!(
            resolver.press(Explorer, system.primary(Key::P), now, 1),
            Dispatch(QuickOpen)
        );
        assert_eq!(
            resolver.press(Explorer, Stroke::control(Key::Tab), now, 1),
            Dispatch(Next)
        );
    }
}

#[test]
fn commands_without_shortcuts_and_panel_focus() {
    assert_eq!(
        vrs_commands::Action::by_id(MaximizePanel.id()),
        Some(MaximizePanel)
    );
    assert!(
        BINDINGS
            .iter()
            .all(|b| b.action().id() != MaximizePanel.id())
    );
    for system in SYSTEMS {
        let mut resolver = Resolver::new(system);
        let now = Instant::now();
        assert_eq!(
            resolver.press(PanelBody, Stroke::plain(Key::F1), now, 1),
            Dispatch(Palette)
        );
        assert_eq!(
            resolver.press(PanelBody, system.primary(Key::J), now, 1),
            Dispatch(Bottom)
        );
        assert_eq!(
            resolver.press(PanelBody, Stroke::plain(Key::Delete), now, 1),
            Ignored
        );
    }
}

#[test]
fn word_shortcuts_are_scoped_to_the_editor_and_platform() {
    let now = Instant::now();
    for system in SYSTEMS {
        let mut resolver = Resolver::new(system);
        let word = |key| Stroke {
            alt: system == Platform::MacOS,
            ctrl: system != Platform::MacOS,
            ..Stroke::plain(key)
        };
        for focus in [Editor, EditorWithSearch] {
            for extend in [false, true] {
                for (key, target) in [
                    (Key::ArrowLeft, Target::WordLeft),
                    (Key::ArrowRight, Target::WordRight),
                ] {
                    let stroke = Stroke {
                        shift: extend,
                        ..word(key)
                    };
                    assert_eq!(
                        resolver.press(focus, stroke, now, 1),
                        Edit(Command::Move { target, extend })
                    );
                }
            }
            for key in [Key::Backspace, Key::Delete] {
                let stroke = word(key);
                assert_eq!(
                    resolver.press(focus, stroke, now, 1),
                    Edit(Command::DeleteWord {
                        backward: key == Key::Backspace
                    })
                );
                for other in [
                    shift(stroke),
                    Stroke {
                        ctrl: true,
                        alt: true,
                        ..stroke
                    },
                    Stroke {
                        meta: true,
                        ..stroke
                    },
                    Stroke {
                        ctrl: stroke.alt,
                        alt: stroke.ctrl,
                        ..stroke
                    },
                ] {
                    assert_eq!(resolver.press(focus, other, now, 1), Ignored);
                }
                for blocked in [SearchField, Composing, Explorer, Blocked] {
                    assert_eq!(resolver.press(blocked, stroke, now, 1), Ignored);
                }
            }
        }
    }
}

#[test]
fn quit_respects_platform_chords_and_modal_contexts() {
    assert_eq!(filtered("workbench.action.quit")[0].action(), Quit);
    for system in SYSTEMS {
        let mut resolver = Resolver::new(system);
        let now = Instant::now();
        let q = system.primary(Key::Q);
        let expected = if system == Platform::Windows {
            Ignored
        } else {
            Dispatch(Quit)
        };
        for focus in [
            Editor,
            EditorWithSearch,
            SearchField,
            Explorer,
            PanelBody,
            vrs_commands::Focus::Extensions,
        ] {
            assert_eq!(resolver.press(focus, q, now, 1), expected);
        }
        for focus in [Blocked, Composing, TabSwitcher] {
            assert_eq!(resolver.press(focus, q, now, 1), Ignored);
        }
        assert_eq!(resolver.press(Editor, shift(q), now, 1), Ignored);
        assert_eq!(
            resolver.press(Editor, Stroke::plain(Key::Q), now, 1),
            Ignored
        );
        if system == Platform::MacOS {
            assert_eq!(
                resolver.press(Editor, Stroke::control(Key::Q), now, 1),
                Ignored
            );
        }
        assert_eq!(
            resolver.press(Editor, system.primary(Key::K), now, 1),
            Waiting
        );
        assert_eq!(resolver.press(Editor, q, now, 1), Cancelled);
    }
}

#[test]
fn sidebar_shortcut_from_side_views_keeps_text_and_modal_keys_local() {
    for system in SYSTEMS {
        let now = Instant::now();
        let mut resolver = Resolver::new(system);
        let toggle = system.primary(Key::B);
        for focus in [Explorer, SearchField, vrs_commands::Focus::Extensions] {
            assert_eq!(resolver.press(focus, toggle, now, 1), Dispatch(Panel));
            assert_eq!(
                resolver.press(focus, Stroke::plain(Key::B), now, 1),
                Ignored
            );
            assert_eq!(resolver.press(focus, shift(toggle), now, 1), Ignored);
            if system == Platform::MacOS {
                assert_eq!(
                    resolver.press(focus, Stroke::control(Key::B), now, 1),
                    Ignored
                );
            }
        }
        for focus in [Blocked, Composing, TabSwitcher] {
            assert_eq!(resolver.press(focus, toggle, now, 1), Ignored);
        }
    }
}

#[test]
fn explorer_uses_primary_shift_e_only_in_workbench_contexts() {
    assert_eq!(ShowExplorer.id(), "workbench.view.explorer");
    for system in SYSTEMS {
        let now = Instant::now();
        let mut resolver = Resolver::new(system);
        let e = system.primary(Key::E);
        for focus in [
            Editor,
            EditorWithSearch,
            Explorer,
            PanelBody,
            SearchField,
            vrs_commands::Focus::Extensions,
        ] {
            assert_eq!(
                resolver.press(focus, shift(e), now, 1),
                Dispatch(ShowExplorer)
            );
            assert_eq!(resolver.press(focus, e, now, 1), Ignored);
        }
        for focus in [Blocked, Composing, TabSwitcher] {
            assert_eq!(resolver.press(focus, shift(e), now, 1), Ignored);
        }
        if system == Platform::MacOS {
            assert_eq!(
                resolver.press(Editor, shift(Stroke::control(Key::E)), now, 1),
                Ignored
            );
        }
        assert_eq!(
            resolver.press(Editor, system.primary(Key::K), now, 1),
            Waiting
        );
        assert_eq!(resolver.press(Editor, shift(e), now, 1), Cancelled);
    }
}

#[test]
fn secondary_side_bar_needs_both_modifiers_and_no_pending_chord() {
    let binding = filtered("workbench.action.toggleAuxiliaryBar")[0];
    assert_eq!(binding.action(), Secondary);
    for system in SYSTEMS {
        let mut resolver = Resolver::new(system);
        let now = Instant::now();
        let primary = system.primary(Key::B);
        let secondary = Stroke {
            alt: true,
            ..primary
        };
        let label = if system == Platform::MacOS {
            "⌘+Alt+B"
        } else {
            "Ctrl+Alt+B"
        };
        assert_eq!(binding.shortcut(system), label);
        assert_eq!(resolver.press(Editor, primary, now, 1), Dispatch(Panel));
        for focus in [
            Editor,
            EditorWithSearch,
            SearchField,
            Explorer,
            PanelBody,
            vrs_commands::Focus::Extensions,
        ] {
            assert_eq!(
                resolver.press(focus, secondary, now, 1),
                Dispatch(Secondary)
            );
            assert_eq!(resolver.press(focus, shift(secondary), now, 1), Ignored);
        }
        for focus in [Blocked, Composing, TabSwitcher] {
            assert_eq!(resolver.press(focus, secondary, now, 1), Ignored);
        }
        assert_eq!(
            resolver.press(Editor, system.primary(Key::K), now, 1),
            Waiting
        );
        assert_eq!(resolver.press(Editor, secondary, now, 1), Cancelled);
        assert_eq!(
            resolver.press(
                Editor,
                Stroke {
                    alt: true,
                    ..Stroke::plain(Key::B)
                },
                now,
                1
            ),
            Ignored
        );
    }
}

#[test]
fn primary_enter_inserts_a_line_only_in_the_editor() {
    let now = Instant::now();
    for platform in SYSTEMS {
        let mut resolver = Resolver::new(platform);
        let enter = platform.primary(Key::Enter);
        for (stroke, above) in [(enter, false), (shift(enter), true)] {
            let action = if above {
                InsertLineAbove
            } else {
                InsertLineBelow
            };
            assert_eq!(action.edit_command(), Some(Command::InsertLine { above }));
            assert_eq!(vrs_commands::Action::by_id(action.id()), Some(action));
            for focus in [Editor, EditorWithSearch] {
                assert_eq!(resolver.press(focus, stroke, now, 1), Dispatch(action));
                assert_eq!(
                    resolver.press(
                        focus,
                        Stroke {
                            alt: true,
                            ..stroke
                        },
                        now,
                        1
                    ),
                    Ignored
                );
            }
            for focus in [
                Composing,
                Blocked,
                SearchField,
                Explorer,
                PanelBody,
                vrs_commands::Focus::Extensions,
            ] {
                assert_eq!(resolver.press(focus, stroke, now, 1), Ignored);
            }
            assert_eq!(
                resolver.press(Editor, platform.primary(Key::K), now, 1),
                Waiting
            );
            assert_eq!(resolver.press(Editor, stroke, now, 1), Cancelled);
        }
        for key in [Stroke::plain(Key::Enter), shift(Stroke::plain(Key::Enter))] {
            assert_eq!(resolver.press(Editor, key, now, 1), Edit(Command::Newline));
        }
    }
}

#[test]
fn visible_tabs_share_the_keyboard_prefix_but_not_the_recent_switcher() {
    let now = Instant::now();
    for system in SYSTEMS {
        let mut resolver = Resolver::new(system);
        let prefix = system.primary(Key::K);
        for (page, arrow, global, local) in [
            (
                Key::PageDown,
                Key::ArrowRight,
                NextEditor,
                NextEditorInGroup,
            ),
            (
                Key::PageUp,
                Key::ArrowLeft,
                PreviousEditor,
                PreviousEditorInGroup,
            ),
        ] {
            let stroke = if system == Platform::MacOS {
                Stroke {
                    alt: true,
                    ..system.primary(arrow)
                }
            } else {
                system.primary(page)
            };
            for focus in [Editor, EditorWithSearch] {
                assert_eq!(resolver.press(focus, stroke, now, 7), Dispatch(global));
                assert_eq!(resolver.press(focus, prefix, now, 7), Waiting);
                assert_eq!(resolver.press(focus, stroke, now, 7), Dispatch(local));
                assert_eq!(resolver.press(focus, prefix, now, 7), Waiting);
                assert_eq!(
                    resolver.press(focus, Stroke::plain(page), now, 7),
                    Cancelled
                );
                assert!(matches!(
                    resolver.press(focus, Stroke::plain(page), now, 7),
                    Edit(_)
                ));
            }
            assert_eq!(resolver.press(Explorer, stroke, now, 7), Dispatch(global));
            for focus in [Blocked, Composing, TabSwitcher, SearchField] {
                assert_eq!(resolver.press(focus, stroke, now, 7), Ignored);
            }
        }
        assert_eq!(resolver.press(Editor, prefix, now, 7), Waiting);
        assert_eq!(
            resolver.press(Editor, system.primary(Key::S), now, 7),
            Dispatch(Keyboard)
        );
        assert_eq!(
            resolver.press(Editor, Stroke::control(Key::Tab), now, 7),
            Dispatch(Next)
        );
    }
}

#[test]
fn mac_brackets_are_complete_shortcuts_only_for_window_navigation() {
    let now = Instant::now();
    for system in SYSTEMS {
        for (key, action) in [
            (Key::BracketLeft, PreviousEditor),
            (Key::BracketRight, NextEditor),
        ] {
            let mut resolver = Resolver::new(system);
            let alternate = shift(Platform::MacOS.primary(key));
            let binding = filtered(action.id())[0];
            let mac = system == Platform::MacOS;
            assert_eq!(binding.alternate(system), mac.then_some(alternate));
            for focus in [
                Editor,
                EditorWithSearch,
                Explorer,
                SearchField,
                PanelBody,
                vrs_commands::Focus::Extensions,
                TabSwitcher,
                Composing,
                Blocked,
            ] {
                let expected = if mac && binding.enabled(focus) {
                    Dispatch(action)
                } else {
                    Ignored
                };
                assert_eq!(resolver.press(focus, alternate, now, 1), expected);
            }
            for plain in [
                Stroke::plain(key),
                shift(Stroke::plain(key)),
                system.primary(key),
                shift(Stroke::control(key)),
                Stroke {
                    alt: true,
                    ..alternate
                },
            ] {
                assert_eq!(resolver.press(Editor, plain, now, 1), Ignored);
            }
            assert_eq!(
                resolver.press(Editor, system.primary(Key::K), now, 1),
                Waiting
            );
            assert_eq!(resolver.press(Editor, alternate, now, 1), Cancelled);
        }
    }
}
