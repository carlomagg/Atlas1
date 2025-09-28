// Enhanced address management for Django admin

(function($) {
    $(document).ready(function() {
        
        // Initialize address management
        initializeAddressManagement();
        
        // Handle dynamic form additions
        $(document).on('formset:added', function(event, $row) {
            initializeAddressRow($row);
        });
        
        function initializeAddressManagement() {
            // Style existing rows
            $('.inline-group .form-row').each(function() {
                initializeAddressRow($(this));
            });
            
            // Add head office validation
            validateHeadOffice();
            
            // Add "Add More Address" button enhancement
            enhanceAddButton();
        }
        
        function initializeAddressRow($row) {
            // Check if this row has head office checked
            var $headOfficeCheckbox = $row.find('input[name*="is_head_office"]');
            
            if ($headOfficeCheckbox.is(':checked')) {
                $row.addClass('head-office');
            }
            
            // Add change handler for head office checkbox
            $headOfficeCheckbox.on('change', function() {
                handleHeadOfficeChange($(this));
            });
            
            // Add validation for required fields
            addFieldValidation($row);
        }
        
        function handleHeadOfficeChange($checkbox) {
            var $currentRow = $checkbox.closest('.form-row');
            
            if ($checkbox.is(':checked')) {
                // Uncheck all other head office checkboxes
                $('.inline-group input[name*="is_head_office"]').not($checkbox).each(function() {
                    $(this).prop('checked', false);
                    $(this).closest('.form-row').removeClass('head-office');
                });
                
                // Mark current row as head office
                $currentRow.addClass('head-office');
                
                // Show confirmation
                showNotification('Head office updated successfully', 'success');
            } else {
                $currentRow.removeClass('head-office');
            }
            
            validateHeadOffice();
        }
        
        function validateHeadOffice() {
            var headOfficeCount = $('.inline-group input[name*="is_head_office"]:checked').length;
            var $warning = $('#head-office-warning');
            
            if (headOfficeCount === 0) {
                if ($warning.length === 0) {
                    $('.inline-group').prepend(
                        '<div id="head-office-warning" class="messagelist">' +
                        '<div class="warning">⚠️ No head office is currently set. Please designate one address as the head office.</div>' +
                        '</div>'
                    );
                }
            } else {
                $warning.remove();
            }
        }
        
        function addFieldValidation($row) {
            // Add real-time validation for required fields
            $row.find('input, select').on('blur', function() {
                var $field = $(this);
                var value = $field.val().trim();
                
                // Basic validation - at least country should be filled
                if ($field.attr('name').includes('country') && !value) {
                    $field.css('border-color', '#dc3545');
                    showFieldError($field, 'Country is required');
                } else {
                    $field.css('border-color', '');
                    hideFieldError($field);
                }
            });
        }
        
        function enhanceAddButton() {
            var $addButton = $('.add-row a');
            if ($addButton.length) {
                $addButton.html('➕ Add New Address');
                
                // Add click handler for better UX
                $addButton.on('click', function() {
                    setTimeout(function() {
                        var $newRow = $('.inline-group .form-row').last();
                        $newRow.find('input[name*="country"]').focus();
                        showNotification('New address form added. Fill in the details below.', 'info');
                    }, 100);
                });
            }
        }
        
        function showNotification(message, type) {
            var $notification = $('<div class="messagelist"><div class="' + type + '">' + message + '</div></div>');
            $('.inline-group').prepend($notification);
            
            setTimeout(function() {
                $notification.fadeOut(function() {
                    $(this).remove();
                });
            }, 3000);
        }
        
        function showFieldError($field, message) {
            hideFieldError($field);
            $field.after('<span class="field-error" style="color: #dc3545; font-size: 12px;">' + message + '</span>');
        }
        
        function hideFieldError($field) {
            $field.siblings('.field-error').remove();
        }
        
        // Add bulk actions for addresses
        addBulkActions();
        
        function addBulkActions() {
            if ($('.inline-group .form-row').length > 1) {
                var $bulkActions = $(
                    '<div class="bulk-actions" style="margin: 10px 0; padding: 10px; background: #f8f9fa; border-radius: 4px;">' +
                    '<strong>Bulk Actions:</strong> ' +
                    '<button type="button" class="btn-clear-all" style="margin-left: 10px; padding: 5px 10px; background: #6c757d; color: white; border: none; border-radius: 3px;">Clear All Addresses</button> ' +
                    '<button type="button" class="btn-validate-all" style="margin-left: 5px; padding: 5px 10px; background: #007cba; color: white; border: none; border-radius: 3px;">Validate All</button>' +
                    '</div>'
                );
                
                $('.inline-group h2').after($bulkActions);
                
                // Clear all handler
                $bulkActions.find('.btn-clear-all').on('click', function() {
                    if (confirm('Are you sure you want to clear all address forms? This action cannot be undone.')) {
                        $('.inline-group .form-row').each(function() {
                            var $row = $(this);
                            $row.find('input[type="text"], input[type="email"], select').val('');
                            $row.find('input[type="checkbox"]').prop('checked', false);
                            $row.removeClass('head-office');
                        });
                        showNotification('All address forms cleared', 'warning');
                        validateHeadOffice();
                    }
                });
                
                // Validate all handler
                $bulkActions.find('.btn-validate-all').on('click', function() {
                    var errors = [];
                    var addressCount = 0;
                    
                    $('.inline-group .form-row').each(function() {
                        var $row = $(this);
                        var hasData = false;
                        
                        $row.find('input[type="text"], select').each(function() {
                            if ($(this).val().trim()) {
                                hasData = true;
                                return false;
                            }
                        });
                        
                        if (hasData) {
                            addressCount++;
                            var country = $row.find('input[name*="country"], select[name*="country"]').val();
                            if (!country) {
                                errors.push('Address ' + addressCount + ': Country is required');
                            }
                        }
                    });
                    
                    if (errors.length > 0) {
                        showNotification('Validation errors: ' + errors.join(', '), 'error');
                    } else if (addressCount > 0) {
                        showNotification('All ' + addressCount + ' addresses are valid!', 'success');
                    } else {
                        showNotification('No addresses to validate', 'info');
                    }
                });
            }
        }
    });
})(django.jQuery);
