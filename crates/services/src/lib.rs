#![forbid(unsafe_code)]
//! Servicios de la sesión. Cada módulo mantiene su estado y desconoce las ventanas.
pub mod extensions;
pub mod files;
pub mod lsp;
pub mod search;
