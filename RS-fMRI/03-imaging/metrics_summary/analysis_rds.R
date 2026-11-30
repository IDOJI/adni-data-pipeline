args <- commandArgs(trailingOnly = TRUE)
schema <- read.delim(file.path(args[1], "schema.tsv"), stringsAsFactors = FALSE)
read_table <- function(file, ...) {
  read.delim(file, check.names = FALSE, stringsAsFactors = FALSE,
             na.strings = c("n/a", "NA", "NaN"), comment.char = "", ...)
}

result <- list()
for (table in unique(schema$table)) {
  fields <- schema[schema$table == table, ]
  result[[table]] <- read_table(file.path(args[1], paste0(table, ".tsv")), colClasses = fields$type)
  stopifnot(identical(names(result[[table]]), fields$column))
}

matrix_header <- scan(args[2], what = character(), sep = "\t", nlines = 1, quiet = TRUE)
fc <- as.matrix(read_table(args[2], row.names = 1,
                           colClasses = c("character", rep("numeric", length(matrix_header) - 1))))
stopifnot(is.numeric(fc), identical(rownames(fc), colnames(fc)),
          identical(colnames(fc), result$roi_features$name),
          identical(colnames(fc), tail(names(result$roi_timeseries), ncol(fc))))
result$fc <- fc
saveRDS(result, args[3])
stopifnot(identical(result, readRDS(args[3])))
