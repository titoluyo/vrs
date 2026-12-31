#import <AppKit/AppKit.h>
#include "reader_test.h"

int readCocoa(quintptr handle, const ReaderSample &sample) {
    // Solo la vista de esta ventana. Sin permisos para inspeccionar otras aplicaciones.
    auto *view = reinterpret_cast<NSView *>(handle);
    id element = [view accessibilityFocusedUIElement];
    CHECK_READER(element && [[element accessibilityRole] isEqualToString:NSAccessibilityTextAreaRole]);
    CHECK_READER([[element accessibilityTitle] isEqualToString:sample.name().toNSString()]);
    CHECK_READER([element accessibilityNumberOfCharacters] == sample.text.size());
    CHECK_READER([[element accessibilityValue] isEqualToString:sample.text.toNSString()]);
    const auto range = [element accessibilitySelectedTextRange];
    CHECK_READER(NSEqualRanges(range, NSMakeRange(sample.start(), sample.selection.size())));
    CHECK_READER([[element accessibilitySelectedText] isEqualToString:sample.selection.toNSString()]);
    return 0;
}
