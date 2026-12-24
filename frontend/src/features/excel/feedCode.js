// Teks yang ditempel di Excel (Power Query) dan Google Sheets untuk membaca link sync
const list = (pNames) => `{${pNames.map((s) => `"${s.replaceAll('"', '""')}"`).join(', ')}}`

// Kolom tanggal/angka dicocokkan dengan yang ada, jadi kolom yang nanti diganti nama atau disembunyikan tidak membuat refresh gagal
export const excelCode = (pUrl, pFeed) => `let
    Source = Csv.Document(Web.Contents("${pUrl}"), [Delimiter = ",", Encoding = 65001, QuoteStyle = QuoteStyle.Csv]),
    Data = Table.PromoteHeaders(Source, [PromoteAllScalars = true]),
    Names = Table.ColumnNames(Data),
    ToDate = (v) => if v = "" then null else try Date.FromText(v, "en-US") otherwise v,
    ToNumber = (v) => if v = "" then null else try Number.FromText(v, "en-US") otherwise v,
    Dates = List.Transform(List.Intersect({Names, ${list(pFeed.Dates)}}), each {_, ToDate, type nullable date}),
    Numbers = List.Transform(List.Intersect({Names, ${list(pFeed.Numbers)}}), each {_, ToNumber, type nullable number}),
    Result = Table.TransformColumns(Data, List.Combine({Dates, Numbers}))
in
    Result`

export const sheetsCode = (pUrl) => `=IMPORTDATA("${pUrl}")`
