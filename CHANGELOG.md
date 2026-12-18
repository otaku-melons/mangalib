# Changelog

All notable changes to this project will be documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.1.0/),
and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

For visual categorization of changes emojis are used in accordance with [gitmoji](https://gitmoji.dev).

## [3.6.0] - 2026-12-18

### ✨ Added
- Chapters auto buying with filters, maximal price option and receipts history.

### 🎨 Changed
- Moderation status stored as ephemeral chapter data.
- Used models for branches and chapters requests validation.
- Option `add_free_publication_date` now accepts key name if enabled.

### 🔥 Removed
- Option `add_moderation_status`.

### 🐛 Fixed
- Chapters with number or volume `0` raises exception.
- On some Linux distributions `tzlocal` warning: _/etc/timezone is deprecated_.

## [3.5.3] - 2026-12-13

### 🔥 Removed
- Manifest.

## [3.5.2] - 2026-12-04

### 🐛 Fixed
- Publication date in some cases unparsable.

## [3.5.1] - 2026-12-04

### ✨ Added
- Amending signals.

### 🎨 Changed
- Attributes collected from all sites, not only for used mirror.

## [3.5.0] - 2026-12-02

### ✨ Added
- Attributes getters for genres and tags.

### 🐛 Fixed
- Attribute `Комикс западный` renamed into `Комикс` in source.

## [3.4.0] - 2026-11-10

### 🎨 Changed
- Parser now distributes as Python package.

## [3.3.2] - 2026-11-04

### 🎨 Changed
- Update descriptions parsing system for styling support.

## [3.3.1] - 2026-10-23

### ✨ Added
- Custom settings typing.

### 🎨 Changed
- Authorization now managed by Melon subsystem.
- Slides parsing mechanism refactoring.
