#include "reader_test.h"
#include <windows.h>
#include <uiautomation.h>
#include <wrl/client.h>

namespace {
using Microsoft::WRL::ComPtr;

// Tanto el nombre como los rangos de UI Automation se devuelven como BSTR.
QString takeString(BSTR value) {
    auto text = QString::fromWCharArray(value, SysStringLen(value));
    SysFreeString(value);
    return text;
}

int inspectText(IUIAutomationElement *editor, const ReaderSample &sample) {
    ComPtr<IUnknown> provider;
    CHECK_READER(SUCCEEDED(editor->GetCurrentPattern(UIA_TextPatternId, &provider)) && provider);
    ComPtr<IUIAutomationTextPattern> text;
    CHECK_READER(SUCCEEDED(provider.As(&text)));
    ComPtr<IUIAutomationTextRange> document;
    CHECK_READER(SUCCEEDED(text->get_DocumentRange(&document)) && document);
    BSTR value = nullptr;
    CHECK_READER(SUCCEEDED(document->GetText(-1, &value)));
    CHECK_READER(takeString(value) == sample.text);
    ComPtr<IUIAutomationTextRangeArray> selection;
    CHECK_READER(SUCCEEDED(text->GetSelection(&selection)) && selection);
    int count = 0;
    CHECK_READER(SUCCEEDED(selection->get_Length(&count)) && count == 1);
    ComPtr<IUIAutomationTextRange> selected;
    CHECK_READER(SUCCEEDED(selection->GetElement(0, &selected)) && selected);
    BSTR fragment = nullptr;
    CHECK_READER(SUCCEEDED(selected->GetText(-1, &fragment)));
    CHECK_READER(takeString(fragment) == sample.selection);
    return 0;
}

int inspectWindow(HWND handle, const ReaderSample &sample) {
    ComPtr<IUIAutomation> automation;
    CHECK_READER(SUCCEEDED(CoCreateInstance(__uuidof(CUIAutomation), nullptr, CLSCTX_INPROC_SERVER,
                                            IID_PPV_ARGS(automation.GetAddressOf()))));
    ComPtr<IUIAutomationElement> root;
    CHECK_READER(SUCCEEDED(automation->ElementFromHandle(handle, &root)) && root);
    // Una pestaña y su editor comparten nombre. Consultar solo los controles de edición.
    ComPtr<IUIAutomationCondition> condition;
    CHECK_READER(SUCCEEDED(automation->CreateTrueCondition(&condition)));
    ComPtr<IUIAutomationElementArray> editors;
    CHECK_READER(SUCCEEDED(root->FindAll(TreeScope_Descendants, condition.Get(), &editors)) && editors);
    int count = 0;
    CHECK_READER(SUCCEEDED(editors->get_Length(&count)) && count > 0);
    int matches = 0;
    for (int i = 0; i < count; ++i) {
        ComPtr<IUIAutomationElement> item;
        CHECK_READER(SUCCEEDED(editors->GetElement(i, &item)) && item);
        CONTROLTYPEID role = 0;
        CHECK_READER(SUCCEEDED(item->get_CurrentControlType(&role)));
        if (role != UIA_EditControlTypeId)
            continue;
        BSTR name = nullptr;
        CHECK_READER(SUCCEEDED(item->get_CurrentName(&name)));
        if (sample.matchesName(takeString(name))) {
            CHECK_READER(inspectText(item.Get(), sample) == 0);
            ++matches;
        }
    }
    CHECK_READER(matches == 1);
    return 0;
}
}

int readWindows(quintptr handle, const ReaderSample &sample) {
    CHECK_READER(SUCCEEDED(CoInitializeEx(nullptr, COINIT_MULTITHREADED)));
    const int result = inspectWindow(reinterpret_cast<HWND>(handle), sample);
    CoUninitialize();
    return result;
}
