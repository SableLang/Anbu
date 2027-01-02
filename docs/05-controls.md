# The controls

`ControlTypes.registry()` has the controls of `Anbu.Controls` by the names that
markup writes, and `AdvancedTypes.register(into:)` adds those of
`Anbu.Controls.Advanced`. Code makes one by its type (`Button(label: "Save")`),
and a sheet selects one by its tag.

The properties are those that markup can set, bind and hear a change of, and the
tables name only a type's own. Each type's comment has examples.

Every element has these:

<!-- begin: element properties -->

`focusable`, `tabIndex`, `text`, `visibility`

<!-- end: element properties -->

and every control these too:

<!-- begin: control properties -->

`accessKey`, `isDisabled`, `size`, `variant`

<!-- end: control properties -->

## Events

| `on:` | Raised when |
|---|---|
| `click`, `dblclick` | a control is activated by a press or a key, or an element is tapped |
| `openchanged` | an overlay or an expander opens or closes, or the first pane of a split view goes or comes back |
| `closing` | Escape, a press outside or a dialog's close button is about to close an overlay, which a handler may refuse |
| `toastclosed` | a toast goes away |
| `submit` | a form is submitted, or Enter is pressed in a field |
| `submitrefused` | a form is not submitted, because of fields that are not valid |
| `fieldselectionchanged` | the caret of a text field, or the other end of its selection, is somewhere else |
| `selectionchanged` | the selection of a multi-select, a tree or a grid changes |
| `scrolled` | a scroll view moves |
| `navigate` | a step of a breadcrumb is clicked |
| `choose` | an item of a radial menu is chosen |
| `accesskey` | a control is reached by its access key |
| `valuecommitted` | a drag of a slider, a range slider, a split view or a scroll bar ends, or a key moves it a step |
| `colorcommitted` | the same of a color picker or a color input, or a color is typed |

For a control's value, `bind:` or `change:` of its property says more than an
event would.

The advanced controls register more, by the names at the top of
`AdvancedTypes.register(into:icons:)`: `rowactivated`, `caretmoved` and others.

## Slots

A child goes to the control's content. With `slot="name"` it goes to a part of
that name: `header` and `footer` of a `Card`, `footer` of a `Dialog`, `header`
of an `Expander` and `second` of a `SplitView`.

A `<template slot="item">` is made for each item of a `Select`, a `ComboBox`, a
`MultiSelect`, a `VirtualizingPanel`, a `VirtualizingGrid` and a `TreeView`. A
`MultiSelect` takes one for `chip` as well. A `<DataGridColumn>` takes one too,
for its cells. A `DataGrid` takes one by a column's heading, for a column added
in code; a column written in markup is better given its own, which stays as the
heading is translated.

## `Anbu.Controls`

<!-- begin: controls -->

| Markup | Tag | Properties |
|---|---|---|
| `<Accordion>` | `accordion` | `allowsMultiple` |
| `<Alert>` | `alert` | `title`, `message`, `icon` |
| `<Avatar>` | `avatar` | `name`, `initials`, `source` |
| `<Badge>` | `badge` |  |
| `<Breadcrumb>` | `breadcrumb` |  |
| `<BreadcrumbItem>` | `breadcrumb-item` | `label`, `icon`, `value` |
| `<Button>` | `button` | `label`, `icon`, `isDefault`, `isCancel` |
| `<Calendar>` | `calendar` | `firstWeekday`, `value`, `minimum`, `maximum`, `today`, `month`, `locale`, `isRequired`, `isReadOnly` |
| `<Card>` | `card` |  |
| `<CheckBox>` | `checkbox` | `label`, `icon`, `isChecked`, `isCheckedByDefault`, `isRequired`, `isReadOnly`, `isIndeterminate` |
| `<ColorInput>` | `color-input` | `isOpen`, `value`, `showsOpacity`, `isRequired`, `isReadOnly` |
| `<ColorPicker>` | `color-picker` | `value`, `showsOpacity`, `isRequired`, `isReadOnly` |
| `<ComboBox>` | `combo-box` | `isOpen`, `placeholder`, `items`, `value`, `isRequired`, `isReadOnly` |
| `<ContextMenu>` | `context-menu` | `placement`, `alignment`, `gap`, `closesOnPressOutside`, `closesOnEscape`, `isOpen`, `label` |
| `<DatePicker>` | `date-picker` | `isOpen`, `placeholder`, `isRequired`, `isReadOnly`, `value`, `minimum`, `maximum`, `today`, `firstWeekday`, `locale`, `dateLength`, `isEditable`, `isClearable` |
| `<DiagnosticsOverlay>` | `diagnostics-overlay` | `showsRegions` |
| `<DiagnosticsPanel>` | `diagnostics-panel` |  |
| `<Dialog>` | `dialog` | `placement`, `alignment`, `gap`, `closesOnPressOutside`, `closesOnEscape`, `isOpen`, `title` |
| `<Drawer>` | `drawer` | `placement`, `alignment`, `gap`, `closesOnPressOutside`, `closesOnEscape`, `isOpen`, `side`, `label` |
| `<EmptyState>` | `empty-state` | `title`, `description` |
| `<Expander>` | `expander` | `title`, `isExpanded` |
| `<Form>` | `form` |  |
| `<Gauge>` | `gauge` | `minimum`, `maximum`, `step`, `orientation`, `smallChange`, `largeChange`, `value`, `warning`, `critical`, `direction`, `sweep` |
| `<GroupBox>` | `group-box` | `title` |
| `<Icon>` | `icon` | `label`, `fillRule`, `viewBox`, `name`, `source`, `mirrors`, `art` |
| `<IconButton>` | `icon-button` | `label`, `icon` |
| `<Image>` | `image` | `source`, `description`, `slice`, `hollowCenter`, `sourceRect`, `pixels` |
| `<KeyValueList>` | `key-value-list` |  |
| `<KeyValueRow>` | `key-value-row` | `label`, `value`, `isHeading` |
| `<KeyboardShortcut>` | `kbd` | `chord` |
| `<LabeledContent>` | `labeled-content` | `label`, `description` |
| `<LevelIndicator>` | `level-indicator` | `minimum`, `maximum`, `step`, `orientation`, `smallChange`, `largeChange`, `value`, `warning`, `critical`, `direction`, `segments` |
| `<Link>` | `link` | `label`, `icon`, `href` |
| `<Menu>` | `menu` | `placement`, `alignment`, `gap`, `closesOnPressOutside`, `closesOnEscape`, `isOpen`, `label` |
| `<MenuBar>` | `menu-bar` |  |
| `<MenuItem>` | `menu-item` | `label`, `icon`, `chord`, `toggle`, `isChecked` |
| `<MultiSelect>` | `multi-select` | `isOpen`, `items`, `isRequired`, `isReadOnly`, `placeholder`, `values` |
| `<NumericInput>` | `numeric-input` | `placeholder`, `isReadOnly`, `isRequired`, `maxLength`, `selectsAllOnFocus`, `caretBlink`, `inputPurpose`, `value`, `minimum`, `maximum`, `step`, `relativeStep`, `decimals`, `isIndeterminate`, `locale` |
| `<Option>` | `option` | `label`, `icon`, `value`, `isSelectedByDefault` |
| `<OptionGroup>` | `option-group` | `label` |
| `<Pagination>` | `pagination` | `pageCount`, `currentPage`, `window` |
| `<Panel>` | `panel` |  |
| `<Popover>` | `popover` | `placement`, `alignment`, `gap`, `closesOnPressOutside`, `closesOnEscape`, `isOpen` |
| `<ProgressBar>` | `progress-bar` | `minimum`, `maximum`, `step`, `orientation`, `smallChange`, `largeChange`, `value`, `isIndeterminate` |
| `<RadialItem>` | `radial-item` | `label`, `icon` |
| `<RadialMenu>` | `radial-menu` | `placement`, `alignment`, `gap`, `closesOnPressOutside`, `closesOnEscape`, `isOpen`, `radius`, `deadZone` |
| `<RadioButton>` | `radio` | `label`, `icon`, `isChecked`, `isCheckedByDefault`, `isRequired`, `isReadOnly`, `value` |
| `<RadioGroup>` | `radio-group` | `value`, `isRequired`, `isReadOnly` |
| `<RangeSlider>` | `range-slider` | `minimum`, `maximum`, `step`, `orientation`, `smallChange`, `largeChange`, `low`, `high`, `isRequired`, `isReadOnly` |
| `<ScrollBar>` | `scrollbar` | `orientation`, `value`, `viewportSize`, `contentSize` |
| `<ScrollView>` | `scroll-view` | `scrollTop`, `scrollLeft`, `isTabStop`, `axes` |
| `<SearchBox>` | `search-box` | `placeholder`, `isReadOnly`, `isRequired`, `maxLength`, `selectsAllOnFocus`, `caretBlink`, `inputPurpose`, `value` |
| `<Section>` | `section` | `title` |
| `<SecureTextBox>` | `secure-textbox` | `placeholder`, `isReadOnly`, `isRequired`, `maxLength`, `selectsAllOnFocus`, `caretBlink`, `inputPurpose`, `value`, `isRevealed` |
| `<Segment>` | `segment` | `label`, `icon`, `isChecked`, `isCheckedByDefault`, `isRequired`, `isReadOnly`, `value` |
| `<SegmentedControl>` | `segmented-control` | `value`, `isRequired`, `isReadOnly` |
| `<Select>` | `select` | `isOpen`, `items`, `isRequired`, `isReadOnly`, `placeholder`, `value` |
| `<Separator>` | `separator` | `orientation` |
| `<Skeleton>` | `skeleton` |  |
| `<Slider>` | `slider` | `minimum`, `maximum`, `step`, `orientation`, `smallChange`, `largeChange`, `value`, `isIndeterminate`, `isRequired`, `isReadOnly` |
| `<Spinner>` | `spinner` | `phase`, `sweep`, `thickness` |
| `<SplitView>` | `split-view` | `orientation`, `ratio`, `minimumRatio`, `firstMinimum`, `secondMinimum`, `isFirstCollapsed`, `isSecondCollapsed`, `collapsible` |
| `<StatusBar>` | `status-bar` | `message` |
| `<Stepper>` | `stepper` | `placeholder`, `isReadOnly`, `isRequired`, `maxLength`, `selectsAllOnFocus`, `caretBlink`, `inputPurpose`, `value`, `minimum`, `maximum`, `step`, `relativeStep`, `decimals`, `isIndeterminate`, `locale` |
| `<Switch>` | `switch` | `label`, `icon`, `isChecked`, `isCheckedByDefault`, `isRequired`, `isReadOnly` |
| `<TabItem>` | `tab` | `label`, `icon` |
| `<Tabs>` | `tabs` | `selectedIndex`, `stripPlacement` |
| `<TextArea>` | `textarea` | `placeholder`, `isReadOnly`, `isRequired`, `maxLength`, `selectsAllOnFocus`, `caretBlink`, `inputPurpose`, `value` |
| `<TextBlock>` | `text` |  |
| `<TextBox>` | `textbox` | `placeholder`, `isReadOnly`, `isRequired`, `maxLength`, `selectsAllOnFocus`, `caretBlink`, `inputPurpose`, `value` |
| `<Toast>` | `toast` | `message`, `duration`, `action`, `icon` |
| `<ToastHost>` | `toast-host` | `maximum` |
| `<ToggleButton>` | `toggle-button` | `label`, `icon`, `isChecked`, `isCheckedByDefault`, `isRequired`, `isReadOnly` |
| `<Toolbar>` | `toolbar` | `orientation` |
| `<Tooltip>` | `tooltip` | `placement`, `alignment`, `gap`, `closesOnPressOutside`, `closesOnEscape`, `isOpen`, `label`, `delay` |
| `<VirtualizingGrid>` | `virtualizing-grid` | `itemCount`, `stretchesTiles` |
| `<VirtualizingPanel>` | `virtualizing-panel` | `itemCount`, `contentWidth`, `listRole` |

<!-- end: controls -->

## `Anbu.Controls.Advanced`

<!-- begin: advanced controls -->

| Markup | Tag | Properties |
|---|---|---|
| `<CodeDiffEditor>` | `code-diff-editor` | `sideBySide`, `ratio`, `hideUnchangedRegions`, `ignoreTrimWhitespace`, `showsReverts`, `contextLines`, `originalSource`, `modifiedSource`, `wordWrap`, `tokenizer`, `language`, `delay`, `budget`, `frameBudget`, `offFrameLines` |
| `<CodeEditor>` | `code-editor` | `tabSize`, `autoIndent`, `autoFold`, `isReadOnly`, `source`, `buffer`, `tokenizer`, `language`, `accessibilitySupport`, `wordWrap`, `wordWrapColumn`, `wrappingIndent`, `dragAndDrop`, `bracketPairColors`, `insertSpaces`, `renderControlCharacters`, `tabMovesFocus`, `minimap`, `quickSuggestions`, `minimapSide`, `minimapScale`, `minimapCharacters`, `bracketPairGuides`, `smoothScrolling`, `cursorAnimation`, `lineNumbersMinChars`, `rulers`, `renderWhitespace`, `indentGuides`, `stickyScroll`, `stickyScrollLines`, `cursorStyle`, `cursorWidth`, `cursorBlinking`, `lineNumbers`, `glyphMargin`, `keepsPlaceholders`, `fitsRows`, `glyphHint`, `placeholder`, `completionReplaces`, `caretBlink` |
| `<CodeMergeEditor>` | `code-merge-editor` | `showsBase`, `resultBetween`, `wordWrap`, `sources` |
| `<CommandPalette>` | `command-palette` |  |
| `<DataGrid>` | `data-grid` | `itemCount`, `allowsMultiple`, `frozenColumns` |
| `<DataGridColumn>` | `data-grid-column` | `header`, `width`, `minimumWidth`, `isFilling`, `isSortable`, `isResizable`, `isHidden` |
| `<DockPanel>` | `dock-panel` | `title`, `isClosable`, `icon` |
| `<DockingHost>` | `docking-host` | `keepsPlaces` |
| `<KeyBindingsView>` | `keybindings-view` |  |
| `<MarkdownView>` | `markdown-view` | `markdown` |
| `<ProblemsView>` | `problems-view` |  |
| `<PropertyGrid>` | `property-grid` |  |
| `<RichTextEditor>` | `rich-text-editor` | `isReadOnly`, `caretBlink`, `buffer` |
| `<TerminalView>` | `terminal-view` | `keptChords`, `altSendsEscape`, `linkSchemes`, `wordCharacters`, `cursorBlink`, `synchronizedOutputLimit`, `columns`, `rows` |
| `<TreeView>` | `tree-view` | `allowsMultiple`, `allowsDrag`, `allowsRename`, `renameOnActivate`, `typeAhead` |

<!-- end: advanced controls -->

There is no list control. A list is a `VirtualizingPanel` with a template, or
an `@for` in a `ScrollView`.
