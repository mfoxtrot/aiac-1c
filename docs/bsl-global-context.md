# Встроенные функции глобального контекста 1С — локальная база знаний

Правило проекта (AGENTS.md): имена функций не угадывать — проверять здесь,
в коде `src/` или в синтакс-помощнике. Этот файл — машиночитаемый перечень
глобального контекста платформы, извлечённый из авторитетных источников
(не «по памяти»).

## Источники и как перевыпустить файл

- `GlobalContext.type` (354 метода, пары EN/RU) — из jar описания платформы
  `com._1c.g5.v8.dt.platform_v8.3.9_1.0.3100.v202609220822.jar` (пул плагинов
  EDT `~/.p2/pool/plugins`, ресурс `resources/v8.3.9/GlobalContext.type`).
  Описание кумулятивное для линейки 8.3: содержит и поздние функции
  (например, `ТекущаяУниверсальнаяДатаВМиллисекундах`); установленная платформа
  проекта — 8.3.27.1859.
- Терминал `BUILTIN` грамматики `Bsl.xtext` (jar `com._1c.g5.v8.dt.bsl_28.1.0`)
  — зарезервированные имена ядра языка: они не могут быть идентификаторами
  и гарантированно существуют как встроенные.
- Извлечение: `unzip -p <jar> resources/v8.3.9/GlobalContext.type |
  grep -o '<methods name="[^"]*" nameRu="[^"]*"'`; перевыпускать при смене
  версии платформы/EDT.

## Ключевые факты (проверены по этому перечню)

- **Математические функции — только английские имена**, русских синонимов
  нет: `Sqrt`, `Pow`, `Log`, `Log10`, `Exp`, `Sin`, `Cos`, `Tan`, `ASin`,
  `ACos`, `ATan`. Написаний `Корень`, `Степень`, `Син`, `Кос`, `Тан`, `Лог`,
  `Эксп` в языке не существует (hotfix при приёмке Дня 22: компиляция
  «Процедура или функция с указанным именем не определена (Корень)»).
- `?(...)` — тернарный оператор — моделируется как метод глобального контекста.
- Русские синонимы есть у строковых функций, функций дат, преобразования
  типов и пр. (`СтрДлина`, `Окр`, `Цел`, `Мин`/`Макс`, `ТипЗнч`…) — см. таблицу.

## Методы глобального контекста (354)

| Английское имя | Русское имя |
|---|---|
| `?` | `?` |
| `ACos` | `ACos` *(только англ.)* |
| `ASin` | `ASin` *(только англ.)* |
| `ATan` | `ATan` *(только англ.)* |
| `Base64Value` | `Base64Значение` |
| `Base64String` | `Base64Строка` |
| `Cos` | `Cos` *(только англ.)* |
| `Exp` | `Exp` *(только англ.)* |
| `Log` | `Log` *(только англ.)* |
| `Log10` | `Log10` *(только англ.)* |
| `Pow` | `Pow` *(только англ.)* |
| `Sin` | `Sin` *(только англ.)* |
| `Sqrt` | `Sqrt` *(только англ.)* |
| `Tan` | `Tan` *(только англ.)* |
| `XMLValue` | `XMLЗначение` |
| `XMLString` | `XMLСтрока` |
| `XMLType` | `XMLТип` |
| `XMLTypeOf` | `XMLТипЗнч` |
| `ActiveWindow` | `АктивноеОкно` |
| `SafeMode` | `БезопасныйРежим` |
| `DataSeparationSafeMode` | `БезопасныйРежимРазделенияДанных` |
| `Boolean` | `Булево` |
| `InputDate` | `ВвестиДату` |
| `InputValue` | `ВвестиЗначение` |
| `InputString` | `ВвестиСтроку` |
| `InputNumber` | `ВвестиЧисло` |
| `CanReadXML` | `ВозможностьЧтенияXML` |
| `DoQueryBox` | `Вопрос` |
| `RestoreValue` | `ВосстановитьЗначение` |
| `Upper` | `ВРег` |
| `UnloadEventLog` | `ВыгрузитьЖурналРегистрации` |
| `UnloadEventLog` | `ВыгрузитьЖурналРегистрации` |
| `ProcessJobs` | `ВыполнитьОбработкуЗаданий` |
| `ExecuteNotifyProcessing` | `ВыполнитьОбработкуОповещения` |
| `VerifyAccessRights` | `ВыполнитьПроверкуПравДоступа` |
| `Eval` | `Вычислить` |
| `Year` | `Год` |
| `FormDataToValue` | `ДанныеФормыВЗначение` |
| `Date` | `Дата` |
| `Day` | `День` |
| `DayOfYear` | `ДеньГода` |
| `WeekDay` | `ДеньНедели` |
| `AddMonth` | `ДобавитьМесяц` |
| `LockDataForEdit` | `ЗаблокироватьДанныеДляРедактирования` |
| `LockApplication` | `ЗаблокироватьРаботуПользователя` |
| `Exit` | `ЗавершитьРаботуСистемы` |
| `LoadAddIn` | `ЗагрузитьВнешнююКомпоненту` |
| `CloseHelp` | `ЗакрытьСправку` |
| `WriteJSON` | `ЗаписатьJSON` |
| `WriteXML` | `ЗаписатьXML` |
| `WriteJSONDate` | `ЗаписатьДатуJSON` |
| `WriteLogEvent` | `ЗаписьЖурналаРегистрации` |
| `FillPropertyValues` | `ЗаполнитьЗначенияСвойств` |
| `RequestUserPermission` | `ЗапроситьРазрешениеПользователя` |
| `RunApp` | `ЗапуститьПриложение` |
| `RunSystem` | `ЗапуститьСистему` |
| `CommitTransaction` | `ЗафиксироватьТранзакцию` |
| `ValueToFormData` | `ЗначениеВДанныеФормы` |
| `ValueToStringInternal` | `ЗначениеВСтрокуВнутр` |
| `ValueToFile` | `ЗначениеВФайл` |
| `ValueIsFilled` | `ЗначениеЗаполнено` |
| `ValueFromStringInternal` | `ЗначениеИзСтрокиВнутр` |
| `ValueFromFile` | `ЗначениеИзФайла` |
| `FromXMLType` | `ИзXMLТипа` |
| `ImportXDTOModel` | `ИмпортМоделиXDTO` |
| `ComputerName` | `ИмяКомпьютера` |
| `UserName` | `ИмяПользователя` |
| `InitializePredefinedData` | `ИнициализироватьПредопределенныеДанные` |
| `ErrorInfo` | `ИнформацияОбОшибке` |
| `MobileDeviceLibraryDir` | `КаталогБиблиотекиМобильногоУстройства` |
| `TempFilesDir` | `КаталогВременныхФайлов` |
| `DocumentsDir` | `КаталогДокументов` |
| `BinDir` | `КаталогПрограммы` |
| `EncodeString` | `КодироватьСтроку` |
| `InfoBaseLocaleCode` | `КодЛокализацииИнформационнойБазы` |
| `CharCode` | `КодСимвола` |
| `System` | `КомандаСистемы` |
| `EndOfYear` | `КонецГода` |
| `EndOfDay` | `КонецДня` |
| `EndOfQuarter` | `КонецКвартала` |
| `EndOfMonth` | `КонецМесяца` |
| `EndOfMinute` | `КонецМинуты` |
| `EndOfWeek` | `КонецНедели` |
| `EndOfHour` | `КонецЧаса` |
| `DataBaseConfigurationChangedDynamically` | `КонфигурацияБазыДанныхИзмененаДинамически` |
| `ConfigurationChanged` | `КонфигурацияИзменена` |
| `CopyFormData` | `КопироватьДанныеФормы` |
| `FileCopy` | `КопироватьФайл` |
| `BriefErrorDescription` | `КраткоеПредставлениеОшибки` |
| `Left` | `Лев` |
| `Max` | `Макс` |
| `ToLocalTime` | `МестноеВремя` |
| `Month` | `Месяц` |
| `Min` | `Мин` |
| `Minute` | `Минута` |
| `ExclusiveMode` | `МонопольныйРежим` |
| `Find` | `Найти` |
| `FindDisallowedXMLCharacters` | `НайтиНедопустимыеСимволыXML` |
| `FindWindowByURL` | `НайтиОкноПоНавигационнойСсылке` |
| `FindMarkedForDeletion` | `НайтиПомеченныеНаУдаление` |
| `FindByRef` | `НайтиПоСсылкам` |
| `FindFiles` | `НайтиФайлы` |
| `BegOfYear` | `НачалоГода` |
| `BegOfDay` | `НачалоДня` |
| `BegOfQuarter` | `НачалоКвартала` |
| `BegOfMonth` | `НачалоМесяца` |
| `BegOfMinute` | `НачалоМинуты` |
| `BegOfWeek` | `НачалоНедели` |
| `BegOfHour` | `НачалоЧаса` |
| `BeginRequestingUserPermission` | `НачатьЗапросРазрешенияПользователя` |
| `BeginRunningApplication` | `НачатьЗапускПриложения` |
| `BeginCopyingFile` | `НачатьКопированиеФайла` |
| `BeginMovingFile` | `НачатьПеремещениеФайла` |
| `BeginAttachingAddIn` | `НачатьПодключениеВнешнейКомпоненты` |
| `BeginAttachingCryptoExtension` | `НачатьПодключениеРасширенияРаботыСКриптографией` |
| `BeginAttachingFileSystemExtension` | `НачатьПодключениеРасширенияРаботыСФайлами` |
| `BeginFindingFiles` | `НачатьПоискФайлов` |
| `BeginGettingTempFilesDir` | `НачатьПолучениеКаталогаВременныхФайлов` |
| `BeginGettingDocumentsDir` | `НачатьПолучениеКаталогаДокументов` |
| `BeginGettingUserDataWorkDir` | `НачатьПолучениеРабочегоКаталогаДанныхПользователя` |
| `BeginGettingFiles` | `НачатьПолучениеФайлов` |
| `BeginPutFile` | `НачатьПомещениеФайла` |
| `BeginPuttingFiles` | `НачатьПомещениеФайлов` |
| `BeginCreateBinaryDataFromFile` | `НачатьСозданиеДвоичныхДанныхИзФайла` |
| `BeginCreatingDirectory` | `НачатьСозданиеКаталога` |
| `BeginTransaction` | `НачатьТранзакцию` |
| `BeginDeletingFiles` | `НачатьУдалениеФайлов` |
| `BeginInstallAddIn` | `НачатьУстановкуВнешнейКомпоненты` |
| `BeginInstallCryptoExtension` | `НачатьУстановкуРасширенияРаботыСКриптографией` |
| `BeginInstallFileSystemExtension` | `НачатьУстановкуРасширенияРаботыСФайлами` |
| `WeekOfYear` | `НеделяГода` |
| `ConnectionStopRequest` | `НеобходимостьЗавершенияСоединения` |
| `InfoBaseSessionNumber` | `НомерСеансаИнформационнойБазы` |
| `InfoBaseConnectionNumber` | `НомерСоединенияИнформационнойБазы` |
| `Lower` | `НРег` |
| `NStr` | `НСтр` |
| `RefreshInterface` | `ОбновитьИнтерфейс` |
| `RefreshObjectsNumbering` | `ОбновитьНумерациюОбъектов` |
| `RefreshReusableValues` | `ОбновитьПовторноИспользуемыеЗначения` |
| `UserInterruptProcessing` | `ОбработкаПрерыванияПользователя` |
| `MergeFiles` | `ОбъединитьФайлы` |
| `Round` | `Окр` |
| `ErrorDescription` | `ОписаниеОшибки` |
| `Notify` | `Оповестить` |
| `NotifyChanged` | `ОповеститьОбИзменении` |
| `DetachLicensingClientParametersRequestHandler` | `ОтключитьОбработчикЗапросаНастроекКлиентаЛицензирования` |
| `DetachIdleHandler` | `ОтключитьОбработчикОжидания` |
| `DetachNotificationHandler` | `ОтключитьОбработчикОповещения` |
| `OpenValue` | `ОткрытьЗначение` |
| `OpenHelpIndex` | `ОткрытьИндексСправки` |
| `OpenHelpContent` | `ОткрытьСодержаниеСправки` |
| `OpenHelp` | `ОткрытьСправку` |
| `OpenForm` | `ОткрытьФорму` |
| `OpenFormModal` | `ОткрытьФормуМодально` |
| `RollbackTransaction` | `ОтменитьТранзакцию` |
| `ClearEventLog` | `ОчиститьЖурналРегистрации` |
| `ClearUserSettings` | `ОчиститьНастройкиПользователя` |
| `ClearMessages` | `ОчиститьСообщения` |
| `AccessParameters` | `ПараметрыДоступа` |
| `GotoURL` | `ПерейтиПоНавигационнойСсылке` |
| `MoveFile` | `ПереместитьФайл` |
| `AttachAddIn` | `ПодключитьВнешнююКомпоненту` |
| `AttachLicensingClientParametersRequestHandler` | `ПодключитьОбработчикЗапросаНастроекКлиентаЛицензирования` |
| `AttachIdleHandler` | `ПодключитьОбработчикОжидания` |
| `AttachNotificationHandler` | `ПодключитьОбработчикОповещения` |
| `AttachCryptoExtension` | `ПодключитьРасширениеРаботыСКриптографией` |
| `AttachFileSystemExtension` | `ПодключитьРасширениеРаботыСФайлами` |
| `DetailErrorDescription` | `ПодробноеПредставлениеОшибки` |
| `ShowInputDate` | `ПоказатьВводДаты` |
| `ShowInputValue` | `ПоказатьВводЗначения` |
| `ShowInputString` | `ПоказатьВводСтроки` |
| `ShowInputNumber` | `ПоказатьВводЧисла` |
| `ShowQueryBox` | `ПоказатьВопрос` |
| `ShowValue` | `ПоказатьЗначение` |
| `ShowErrorInfo` | `ПоказатьИнформациюОбОшибке` |
| `ShowOnMap` | `ПоказатьНаКарте` |
| `ShowUserNotification` | `ПоказатьОповещениеПользователя` |
| `ShowMessageBox` | `ПоказатьПредупреждение` |
| `UserFullName` | `ПолноеИмяПользователя` |
| `GetCOMObject` | `ПолучитьCOMОбъект` |
| `GetXMLType` | `ПолучитьXMLТип` |
| `GetAddressByLocation` | `ПолучитьАдресПоМестоположению` |
| `GetSessionsLock` | `ПолучитьБлокировкуСеансов` |
| `GetConnectionsLock` | `ПолучитьБлокировкуУстановкиСоединений` |
| `GetHibernateSessionTerminateTime` | `ПолучитьВремяЗавершенияСпящегоСеанса` |
| `GetPassiveSessionHibernateTime` | `ПолучитьВремяЗасыпанияПассивногоСеанса` |
| `GetLockWaitTime` | `ПолучитьВремяОжиданияБлокировкиДанных` |
| `GetChoiceData` | `ПолучитьДанныеВыбора` |
| `GetLicensingClientAdditionalParameter` | `ПолучитьДополнительныйПараметрКлиентаЛицензирования` |
| `GetAvailableLocaleCodes` | `ПолучитьДопустимыеКодыЛокализации` |
| `GetAvailableTimeZones` | `ПолучитьДопустимыеЧасовыеПояса` |
| `GetClientApplicationCaption` | `ПолучитьЗаголовокКлиентскогоПриложения` |
| `GetCaption` | `ПолучитьЗаголовокСистемы` |
| `GetEventLogFilterValues` | `ПолучитьЗначенияОтбораЖурналаРегистрации` |
| `GetConfigurationID` | `ПолучитьИдентификаторКонфигурации` |
| `GetFromTempStorage` | `ПолучитьИзВременногоХранилища` |
| `GetTempFileName` | `ПолучитьИмяВременногоФайла` |
| `GetLicensingClientName` | `ПолучитьИмяКлиентаЛицензирования` |
| `GetClientDisplaysInformation` | `ПолучитьИнформациюЭкрановКлиента` |
| `GetEventLogUsing` | `ПолучитьИспользованиеЖурналаРегистрации` |
| `GetEventLogEventUse` | `ПолучитьИспользованиеСобытияЖурналаРегистрации` |
| `GetShortApplicationCaption` | `ПолучитьКраткийЗаголовокПриложения` |
| `GetAppearanceTemplate` | `ПолучитьМакетОформления` |
| `GetAllFilesMask` | `ПолучитьМаскуВсеФайлы` |
| `GetClientAllFilesMask` | `ПолучитьМаскуВсеФайлыКлиента` |
| `GetServerAllFilesMask` | `ПолучитьМаскуВсеФайлыСервера` |
| `GetLocationByAddress` | `ПолучитьМестоположениеПоАдресу` |
| `GetUserPasswordMinLength` | `ПолучитьМинимальнуюДлинуПаролейПользователей` |
| `GetURL` | `ПолучитьНавигационнуюСсылку` |
| `GetInfoBaseURL` | `ПолучитьНавигационнуюСсылкуИнформационнойБазы` |
| `GetDataBaseConfigurationUpdate` | `ПолучитьОбновлениеКонфигурацииБазыДанных` |
| `GetInfoBasePredefinedData` | `ПолучитьОбновлениеПредопределенныхДанныхИнформационнойБазы` |
| `GetCommonTemplate` | `ПолучитьОбщийМакет` |
| `GetCommonForm` | `ПолучитьОбщуюФорму` |
| `GetWindows` | `ПолучитьОкна` |
| `GetRealTimeTimestamp` | `ПолучитьОперативнуюОтметкуВремени` |
| `GetSafeModeDisabled` | `ПолучитьОтключениеБезопасногоРежима` |
| `GetInterfaceFunctionalOptionParameters` | `ПолучитьПараметрыФункциональныхОпцийИнтерфейса` |
| `GetPredefinedValueFullName` | `ПолучитьПолноеИмяПредопределенногоЗначения` |
| `GetURLsPresentations` | `ПолучитьПредставленияНавигационныхСсылок` |
| `GetUserPasswordStrengthCheck` | `ПолучитьПроверкуСложностиПаролейПользователей` |
| `GetPathSeparator` | `ПолучитьРазделительПути` |
| `GetClientPathSeparator` | `ПолучитьРазделительПутиКлиента` |
| `GetServerPathSeparator` | `ПолучитьРазделительПутиСервера` |
| `GetInfoBaseSessions` | `ПолучитьСеансыИнформационнойБазы` |
| `GetClientConnectionSpeed` | `ПолучитьСкоростьКлиентскогоСоединения` |
| `GetInfoBaseConnections` | `ПолучитьСоединенияИнформационнойБазы` |
| `GetUserMessages` | `ПолучитьСообщенияПользователю` |
| `GetObjectAndFormAttributeConformity` | `ПолучитьСоответствиеОбъектаИРеквизитаФормы` |
| `GetObjectAndFormConformity` | `ПолучитьСоответствиеОбъектаИФормы` |
| `GetStandardODataInterfaceContent` | `ПолучитьСоставСтандартногоИнтерфейсаOData` |
| `GetDBStorageStructureInfo` | `ПолучитьСтруктуруХраненияБазыДанных` |
| `GetCurrentInfoBaseSession` | `ПолучитьТекущийСеансИнформационнойБазы` |
| `GetFile` | `ПолучитьФайл` |
| `GetFiles` | `ПолучитьФайлы` |
| `GetForm` | `ПолучитьФорму` |
| `GetFunctionalOption` | `ПолучитьФункциональнуюОпцию` |
| `GetInterfaceFunctionalOption` | `ПолучитьФункциональнуюОпциюИнтерфейса` |
| `GetInfoBaseTimeZone` | `ПолучитьЧасовойПоясИнформационнойБазы` |
| `WindowsUsers` | `ПользователиWindows` |
| `OSUsers` | `ПользователиОС` |
| `PutToTempStorage` | `ПоместитьВоВременноеХранилище` |
| `PutFile` | `ПоместитьФайл` |
| `PutFiles` | `ПоместитьФайлы` |
| `Right` | `Прав` |
| `AccessRight` | `ПравоДоступа` |
| `PredefinedValue` | `ПредопределенноеЗначение` |
| `LocaleCodePresentation` | `ПредставлениеКодаЛокализации` |
| `PeriodPresentation` | `ПредставлениеПериода` |
| `RightPresentation` | `ПредставлениеПрава` |
| `ApplicationPresentation` | `ПредставлениеПриложения` |
| `EventLogEventPresentation` | `ПредставлениеСобытияЖурналаРегистрации` |
| `TimeZonePresentation` | `ПредставлениеЧасовогоПояса` |
| `DoMessageBox` | `Предупреждение` |
| `Terminate` | `ПрекратитьРаботуСистемы` |
| `PrivilegedMode` | `ПривилегированныйРежим` |
| `ProceedCall` | `ПродолжитьВызов` |
| `ReadJSON` | `ПрочитатьJSON` |
| `ReadXML` | `ПрочитатьXML` |
| `ReadJSONDate` | `ПрочитатьДатуJSON` |
| `IsBlankString` | `ПустаяСтрока` |
| `UserDataWorkDir` | `РабочийКаталогДанныхПользователя` |
| `UnlockDataForEdit` | `РазблокироватьДанныеДляРедактирования` |
| `SplitFile` | `РазделитьФайл` |
| `DisconnectExternalDataSource` | `РазорватьСоединениеСВнешнимИсточникомДанных` |
| `DecodeString` | `РаскодироватьСтроку` |
| `IsInRole` | `РольДоступна` |
| `Second` | `Секунда` |
| `Beep` | `Сигнал` |
| `Char` | `Символ` |
| `CopyEventLog` | `СкопироватьЖурналРегистрации` |
| `DaylightTimeOffset` | `СмещениеЛетнегоВремени` |
| `StandardTimeOffset` | `СмещениеСтандартногоВремени` |
| `ConcatBinaryDataBuffers` | `СоединитьБуферыДвоичныхДанных` |
| `CreateDirectory` | `СоздатьКаталог` |
| `CreateXDTOFactory` | `СоздатьФабрикуXDTO` |
| `TrimL` | `СокрЛ` |
| `TrimAll` | `СокрЛП` |
| `TrimR` | `СокрП` |
| `Message` | `Сообщить` |
| `Status` | `Состояние` |
| `SaveValue` | `СохранитьЗначение` |
| `SaveUserSettings` | `СохранитьНастройкиПользователя` |
| `Mid` | `Сред` |
| `StrLen` | `СтрДлина` |
| `StrEndsWith` | `СтрЗаканчиваетсяНа` |
| `StrReplace` | `СтрЗаменить` |
| `StrFind` | `СтрНайти` |
| `StrStartWith` | `СтрНачинаетсяС` |
| `String` | `Строка` |
| `InfoBaseConnectionString` | `СтрокаСоединенияИнформационнойБазы` |
| `StrGetLine` | `СтрПолучитьСтроку` |
| `StrSplit` | `СтрРазделить` |
| `StrConcat` | `СтрСоединить` |
| `StrCompare` | `СтрСравнить` |
| `StrOccurrenceCount` | `СтрЧислоВхождений` |
| `StrLineCount` | `СтрЧислоСтрок` |
| `StrTemplate` | `СтрШаблон` |
| `CurrentDate` | `ТекущаяДата` |
| `CurrentSessionDate` | `ТекущаяДатаСеанса` |
| `CurrentUniversalDate` | `ТекущаяУниверсальнаяДата` |
| `CurrentUniversalDateInMilliseconds` | `ТекущаяУниверсальнаяДатаВМиллисекундах` |
| `ClientApplicationInterfaceCurrentVariant` | `ТекущийВариантИнтерфейсаКлиентскогоПриложения` |
| `ClientApplicationBaseFontCurrentVariant` | `ТекущийВариантОсновногоШрифтаКлиентскогоПриложения` |
| `CurrentLocaleCode` | `ТекущийКодЛокализации` |
| `CurrentRunMode` | `ТекущийРежимЗапуска` |
| `CurrentLanguage` | `ТекущийЯзык` |
| `CurrentSystemLanguage` | `ТекущийЯзыкСистемы` |
| `Type` | `Тип` |
| `TypeOf` | `ТипЗнч` |
| `TransactionActive` | `ТранзакцияАктивна` |
| `Title` | `ТРег` |
| `EraseInfoBaseData` | `УдалитьДанныеИнформационнойБазы` |
| `DeleteFromTempStorage` | `УдалитьИзВременногоХранилища` |
| `DeleteObjects` | `УдалитьОбъекты` |
| `DeleteFiles` | `УдалитьФайлы` |
| `ToUniversalTime` | `УниверсальноеВремя` |
| `SetSafeMode` | `УстановитьБезопасныйРежим` |
| `SetDataSeparationSafeMode` | `УстановитьБезопасныйРежимРазделенияДанных` |
| `SetSessionsLock` | `УстановитьБлокировкуСеансов` |
| `SetConnectionsLock` | `УстановитьБлокировкуУстановкиСоединений` |
| `InstallAddIn` | `УстановитьВнешнююКомпоненту` |
| `SetHibernateSessionTerminateTime` | `УстановитьВремяЗавершенияСпящегоСеанса` |
| `SetPassiveSessionHibernateTime` | `УстановитьВремяЗасыпанияПассивногоСеанса` |
| `SetLockWaitTime` | `УстановитьВремяОжиданияБлокировкиДанных` |
| `SetClientApplicationCaption` | `УстановитьЗаголовокКлиентскогоПриложения` |
| `SetCaption` | `УстановитьЗаголовокСистемы` |
| `SetEventLogUsing` | `УстановитьИспользованиеЖурналаРегистрации` |
| `SetEventLogEventUse` | `УстановитьИспользованиеСобытияЖурналаРегистрации` |
| `SetShortApplicationCaption` | `УстановитьКраткийЗаголовокПриложения` |
| `SetUserPasswordMinLength` | `УстановитьМинимальнуюДлинуПаролейПользователей` |
| `SetExclusiveMode` | `УстановитьМонопольныйРежим` |
| `SetLicensingClientParameters` | `УстановитьНастройкиКлиентаЛицензирования` |
| `SetInfoBasePredefinedDataUpdate` | `УстановитьОбновлениеПредопределенныхДанныхИнформационнойБазы` |
| `SetSafeModeDisabled` | `УстановитьОтключениеБезопасногоРежима` |
| `SetInterfaceFunctionalOptionParameters` | `УстановитьПараметрыФункциональныхОпцийИнтерфейса` |
| `SetPrivilegedMode` | `УстановитьПривилегированныйРежим` |
| `SetUserPasswordStrengthCheck` | `УстановитьПроверкуСложностиПаролейПользователей` |
| `InstallCryptoExtension` | `УстановитьРасширениеРаботыСКриптографией` |
| `InstallFileSystemExtension` | `УстановитьРасширениеРаботыСФайлами` |
| `ConnectExternalDataSource` | `УстановитьСоединениеСВнешнимИсточникомДанных` |
| `SetObjectAndFormAttributeConformity` | `УстановитьСоответствиеОбъектаИРеквизитаФормы` |
| `SetObjectAndFormConformity` | `УстановитьСоответствиеОбъектаИФормы` |
| `SetStandardODataInterfaceContent` | `УстановитьСоставСтандартногоИнтерфейсаOData` |
| `SetInfoBaseTimeZone` | `УстановитьЧасовойПоясИнформационнойБазы` |
| `SetSessionTimeZone` | `УстановитьЧасовойПоясСеанса` |
| `Format` | `Формат` |
| `Int` | `Цел` |
| `Hour` | `Час` |
| `TimeZone` | `ЧасовойПояс` |
| `SessionTimeZone` | `ЧасовойПоясСеанса` |
| `Number` | `Число` |
| `NumberInWords` | `ЧислоПрописью` |
| `IsTempStorageURL` | `ЭтоАдресВременногоХранилища` |
